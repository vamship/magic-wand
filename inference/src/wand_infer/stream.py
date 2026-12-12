"""Live video: ``GET /api/stream`` sends the camera as MJPEG.

The engine is looked up on every request, because a new one is made each
time the journey begins. One encoded frame is shared by every browser.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import cv2
import numpy as np
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from wand_infer.engine import VIEWS, CaptureEngine
from wand_infer.server import InvalidRequestError

BOUNDARY = "frame"
MEDIA_TYPE = f"multipart/x-mixed-replace; boundary={BOUNDARY}"
JPEG_QUALITY = 80
WAIT_S = 0.5


def encode_jpeg(image: np.ndarray, quality: int = JPEG_QUALITY) -> bytes:
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("cannot encode a frame as JPEG")
    return data.tobytes()


def make_part(jpeg: bytes) -> bytes:
    header = (
        f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
        f"Content-Length: {len(jpeg)}\r\n\r\n"
    )
    return header.encode("ascii") + jpeg + b"\r\n"


class StreamService:
    def __init__(
        self,
        get_engine: Callable[[], CaptureEngine | None],
        quality: int = JPEG_QUALITY,
        wait_s: float = WAIT_S,
    ) -> None:
        self._get_engine = get_engine
        self._quality = quality
        self._wait_s = wait_s
        self._encoded: dict[tuple[int, str], tuple[int, bytes]] = {}
        self.connections = 0
        self.router = APIRouter()
        self.router.add_api_route("/stream", self.stream, methods=["GET"])

    async def stream(
        self, request: Request, view: str = "camera"
    ) -> StreamingResponse:
        if view not in VIEWS:
            raise InvalidRequestError(
                f"view must be one of {', '.join(VIEWS)}, not {view!r}"
            )
        return StreamingResponse(
            self._parts(request, view),
            media_type=MEDIA_TYPE,
            headers={"Cache-Control": "no-store"},
        )

    def _part_for(self, engine, view: str, number: int, image) -> bytes:
        key = (id(engine), view)
        cached = self._encoded.get(key)
        if cached is not None and cached[0] == number:
            return cached[1]
        part = make_part(encode_jpeg(image, self._quality))
        self._encoded[key] = (number, part)
        return part

    async def _parts(self, request: Request, view: str):
        self.connections += 1
        last, current = 0, None
        try:
            while not await request.is_disconnected():
                engine = self._get_engine()
                if engine is None or not engine.running:
                    last, current = 0, None
                    await asyncio.sleep(self._wait_s)
                    continue
                if engine is not current:
                    last, current = 0, engine
                newest = await asyncio.to_thread(
                    engine.wait_for_frame, view, last, self._wait_s
                )
                if newest is not None:
                    last, image = newest
                    yield self._part_for(engine, view, last, image)
        finally:
            self.connections -= 1
