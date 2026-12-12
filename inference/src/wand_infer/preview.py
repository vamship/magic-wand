"""A live view of a camera at the Gate, before the journey begins.

The wizard can see which camera is which. As in the data collection
application, one thread owns the camera: it opens, reads and closes it, and
publishes the latest picture. Requests only ask the thread to show a camera
and wait for its pictures, so no request ever touches the camera. One camera
is shown at a time; it is let go of when another is chosen, when no browser
is watching, and before the journey begins (a camera can be opened by one
user at a time).
"""

from __future__ import annotations

import asyncio
import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any

import numpy as np

from wand_core.sources import CameraMode, FrameSource, FrameSourceError
from wand_infer.stream import encode_jpeg, make_part

IDLE_WAIT_S = 0.1
UNWATCHED_S = 2.0  # the camera is let go of after this long unwatched
NEW_PICTURE_WAIT_S = 0.5
OPEN_WAIT_S = 15.0


class PreviewError(RuntimeError):
    """The camera could not be shown; the message says why."""


class CameraPreview:
    def __init__(
        self,
        source_factory: Callable[[int, CameraMode], FrameSource],
        mode: CameraMode,
        mirror: bool,
        is_busy: Callable[[], bool],
    ) -> None:
        self._source_factory = source_factory
        self._mode = mode
        self._mirror = mirror
        self._is_busy = is_busy
        self._commands: queue.Queue[tuple[Callable[[], Any], Future]] = (
            queue.Queue()
        )
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()
        self._start_lock = threading.Lock()
        self._picture = threading.Condition()
        self._number = 0
        self._jpeg: bytes | None = None
        self._shown = 0  # which showing the pictures belong to
        self._watched_at = time.monotonic()
        self._source: FrameSource | None = None  # the thread's alone

    # --- Requests (any thread) ---------------------------------------------

    def _submit(self, work: Callable[[], Any]) -> Future:
        with self._start_lock:
            if self._thread is None or not self._thread.is_alive():
                self._stopping.clear()
                self._thread = threading.Thread(
                    target=self._run, name="camera-preview", daemon=True
                )
                self._thread.start()
        future: Future = Future()
        self._commands.put((work, future))
        return future

    def show(self, index: int) -> int:
        """Show camera ``index``, letting go of any other. Returns the
        number of the showing, or raises ``PreviewError`` with the reason."""
        if self._is_busy():
            raise PreviewError("the camera is in use; end the journey first")
        self._watched_at = time.monotonic()
        try:
            return self._submit(lambda: self._open(index)).result(OPEN_WAIT_S)
        except FrameSourceError as error:
            raise PreviewError(str(error)) from error
        except TimeoutError as error:
            raise PreviewError("the camera did not open in time") from error

    def stop(self) -> None:
        """Let go of the camera and wait until it is free."""
        with self._start_lock:
            running = self._thread is not None and self._thread.is_alive()
        if running:
            self._submit(self._close).result(OPEN_WAIT_S)

    def shutdown(self) -> None:
        self.stop()
        self._stopping.set()

    async def parts(self, request, shown: int):
        """The multipart parts of the live view of showing ``shown``; ends
        when the browser goes, or another camera is shown."""
        seen = 0
        while not await request.is_disconnected():
            self._watched_at = time.monotonic()
            got = await asyncio.to_thread(self._wait_newer, seen, shown)
            if got is None:
                if self._shown != shown:
                    return
                continue
            seen, jpeg = got
            yield make_part(jpeg)

    def _wait_newer(self, seen: int, shown: int) -> tuple[int, bytes] | None:
        with self._picture:
            self._picture.wait_for(
                lambda: self._shown != shown or self._fresh(seen),
                NEW_PICTURE_WAIT_S,
            )
            if self._shown != shown or not self._fresh(seen):
                return None
            return self._number, self._jpeg

    def _fresh(self, seen: int) -> bool:
        return self._jpeg is not None and self._number > seen

    # --- The thread --------------------------------------------------------

    def _run(self) -> None:
        try:
            while not self._stopping.is_set():
                self._drain(block=self._source is None)
                if self._source is None:
                    continue
                if time.monotonic() - self._watched_at > UNWATCHED_S:
                    self._close()
                    continue
                try:
                    frame = self._source.read()
                except FrameSourceError:
                    frame = None
                if frame is None:
                    self._stopping.wait(0.005)
                    continue
                self._publish(frame.image)
        finally:
            self._close()

    def _drain(self, block: bool) -> None:
        try:
            item = self._commands.get(timeout=IDLE_WAIT_S if block else 0)
        except queue.Empty:
            return
        while True:
            work, future = item
            try:
                future.set_result(work())
            except Exception as error:  # noqa: BLE001 - goes to the caller
                future.set_exception(error)
            try:
                item = self._commands.get_nowait()
            except queue.Empty:
                return

    def _open(self, index: int) -> int:
        self._close()
        source = self._source_factory(index, self._mode)
        source.open()
        self._source = source
        self._watched_at = time.monotonic()
        with self._picture:
            self._shown += 1
            self._jpeg = None
            self._picture.notify_all()
            return self._shown

    def _close(self) -> None:
        source, self._source = self._source, None
        if source is not None:
            source.close()
        with self._picture:
            self._shown += 1  # ends the streams of the camera let go of
            self._jpeg = None
            self._picture.notify_all()

    def _publish(self, image: np.ndarray) -> None:
        if self._mirror:
            image = image[:, ::-1]
        jpeg = encode_jpeg(np.ascontiguousarray(image))
        with self._picture:
            self._number += 1
            self._jpeg = jpeg
            self._picture.notify_all()
