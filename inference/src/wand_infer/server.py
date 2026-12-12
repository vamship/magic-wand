"""Application Server: the one door into the application.

It serves the Web UI files, the event stream and the HTTP interface, and
holds no recognition logic (``inference/docs/design.md`` section 4.2).
Errors are ``{"error": {"code", "message"}}``: 400 for bad input, 404 for
unknown ids and 409 for requests the journey cannot honor now.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import uuid
from collections import deque
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from wand_core.casing import to_camel
from wand_infer.state import ApplicationState
from wand_infer.trigger import ActionEvent

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
HEARTBEAT_S = 15.0
MOTION_QUEUE_LIMIT = 30
ACTION_QUEUE_LIMIT = 50


class RevalidatedStaticFiles(StaticFiles):
    """Static files the browser must check before reusing them."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


# --- Errors ------------------------------------------------------------------


class ApiError(Exception):
    status = 400
    code = "invalid_request"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class InvalidRequestError(ApiError):
    status = 400


class NotFoundError(ApiError):
    status = 404
    code = "not_found"


class ConflictError(ApiError):
    status = 409
    code = "conflict"


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def _error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(error_body(code, message), status_code=status)


# --- Events ------------------------------------------------------------------


class EventClient:
    """The queue of events waiting for one browser.

    A new ``state`` replaces one still waiting (it is a whole snapshot);
    old ``motion`` events are dropped when the browser falls behind;
    ``action`` events are kept, because each is performed once.
    """

    def __init__(
        self,
        motion_limit: int = MOTION_QUEUE_LIMIT,
        action_limit: int = ACTION_QUEUE_LIMIT,
    ) -> None:
        self._events: deque[tuple[str, str]] = deque()
        self._motion_limit = motion_limit
        self._action_limit = action_limit
        self._wakeup = asyncio.Event()

    def __len__(self) -> int:
        return len(self._events)

    def push(self, kind: str, data: str) -> None:
        if kind == "state":
            self._events = deque(e for e in self._events if e[0] != "state")
        self._events.append((kind, data))
        limit = {
            "motion": self._motion_limit,
            "action": self._action_limit,
        }.get(kind)
        if limit is not None:
            same = [e for e in self._events if e[0] == kind]
            for _ in range(len(same) - limit):
                self._events.remove(same.pop(0))
        self._wakeup.set()

    async def next(self, timeout: float) -> tuple[str, str] | None:
        while not self._events:
            self._wakeup.clear()
            try:
                await asyncio.wait_for(self._wakeup.wait(), timeout)
            except asyncio.TimeoutError:
                return None
        return self._events.popleft()


class EventHub:
    """Sends state, motion and action events to every browser."""

    def __init__(self, state: ApplicationState) -> None:
        self._state = state
        self._clients: set[EventClient] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        # A new id each time the server starts, so a page left open from an
        # earlier run knows to load itself again.
        self.server_id = uuid.uuid4().hex

    @property
    def client_count(self) -> int:
        return len(self._clients)

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def connect(self) -> EventClient:
        client = EventClient()
        client.push("hello", json.dumps({"serverId": self.server_id}))
        client.push("state", self._state.snapshot.to_json())
        self._clients.add(client)
        return client

    def disconnect(self, client: EventClient) -> None:
        self._clients.discard(client)

    # Called from other threads; the work is handed to the event loop.

    def on_state(self, snapshot) -> None:
        self._dispatch("state", snapshot.to_json())

    def on_motion(self, reading: dict) -> None:
        self._dispatch("motion", json.dumps(reading))

    def on_action(self, event: ActionEvent) -> None:
        data = {
            to_camel(f.name): getattr(event, f.name)
            for f in dataclasses.fields(event)
        }
        self._dispatch("action", json.dumps(data))

    def _dispatch(self, kind: str, data: str) -> None:
        loop = self._loop
        if loop is None or loop.is_closed() or not self._clients:
            return
        loop.call_soon_threadsafe(self._deliver, kind, data)

    def _deliver(self, kind: str, data: str) -> None:
        for client in list(self._clients):
            client.push(kind, data)


def format_event(name: str, data: str) -> str:
    return f"event: {name}\ndata: {data}\n\n"


async def _event_stream(hub: EventHub, request: Request, heartbeat_s: float):
    client = hub.connect()
    try:
        while not await request.is_disconnected():
            event = await client.next(heartbeat_s)
            yield ": heartbeat\n\n" if event is None else format_event(*event)
    finally:
        hub.disconnect(client)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(request: Request, error: ApiError) -> JSONResponse:
        return _error_response(error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}"
            for e in error.errors()
        )
        return _error_response(400, "invalid_request", problems)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(
        request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        code = "not_found" if error.status_code == 404 else "invalid_request"
        return _error_response(error.status_code, code, str(error.detail))


def build_app(
    state: ApplicationState,
    hub: EventHub,
    routers: list,
    static_dir: Path | None = STATIC_DIR,
    heartbeat_s: float = HEARTBEAT_S,
    on_shutdown: Callable[[], None] | None = None,
) -> FastAPI:
    """The web application; ``routers`` are mounted under ``/api``."""
    state.subscribe(hub.on_state)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        hub.bind(asyncio.get_running_loop())
        try:
            yield
        finally:
            if on_shutdown is not None:
                on_shutdown()

    app = FastAPI(title="Magic Wand", lifespan=lifespan)
    app.state.hub = hub
    install_error_handlers(app)

    from fastapi import APIRouter

    api = APIRouter(prefix="/api")

    @api.get("/state")
    def get_state() -> dict:
        return state.snapshot.to_json_dict()

    @api.get("/events")
    async def get_events(request: Request) -> StreamingResponse:
        return StreamingResponse(
            _event_stream(hub, request, heartbeat_s),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    for router in routers:
        api.include_router(router)
    app.include_router(api)
    if static_dir is not None and Path(static_dir).is_dir():
        app.mount(
            "/",
            RevalidatedStaticFiles(directory=static_dir, html=True),
            name="ui",
        )
    return app
