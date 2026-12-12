"""A live view of a camera at the Gate, before the journey begins.

The wizard can see which camera is which. One camera is shown at a time; it
is let go of when another is chosen, when the browser leaves, and before the
journey begins, because a camera can be opened by one user at a time.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable

from wand_core.sources import CameraMode, FrameSource, FrameSourceError
from wand_infer.stream import encode_jpeg, make_part

FRAME_PAUSE_S = 0.03
STOP_WAIT_S = 1.5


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
        self._lock = threading.Lock()
        self._io = threading.Lock()
        self._closed: list[FrameSource] = []
        self._current: (
            tuple[threading.Event, threading.Event, FrameSource] | None
        ) = None

    def stop(self) -> None:
        """Let go of the camera being shown, and wait until it is free."""
        with self._lock:
            current, self._current = self._current, None
        if current is not None:
            cancel, closed, source = current
            cancel.set()
            if not closed.wait(STOP_WAIT_S):
                # The browser never started reading: free the camera here.
                self._close(source, closed)

    def open(self, index: int) -> FrameSource:
        """Open a camera for showing; any other being shown is let go of."""
        if self._is_busy():
            raise PreviewError("the camera is in use; end the journey first")
        self.stop()
        source = self._source_factory(index, self._mode)
        try:
            source.open()
        except FrameSourceError as error:
            raise PreviewError(str(error)) from error
        with self._lock:
            self._current = (threading.Event(), threading.Event(), source)
        return source

    def _read(self, source: FrameSource):
        # A read that is under way cannot be cancelled, and closing a camera
        # during a read crashes the process; so both take the same lock.
        with self._io:
            if source in self._closed:
                return None
            return source.read()

    def _close(self, source: FrameSource, closed: threading.Event) -> None:
        with self._io:
            if source not in self._closed:
                self._closed.append(source)
                source.close()
        closed.set()

    async def parts(self, request, source: FrameSource):
        """The multipart parts of the live view; ends when the browser goes,
        another camera is chosen or the journey begins."""
        with self._lock:
            current = self._current
        cancel, closed, _ = current
        try:
            while not cancel.is_set() and not await request.is_disconnected():
                frame = await asyncio.to_thread(self._read, source)
                if frame is None:
                    await asyncio.sleep(0.02)
                    continue
                image = frame.image
                if self._mirror:
                    image = image[:, ::-1]
                yield make_part(encode_jpeg(image.copy()))
                await asyncio.sleep(FRAME_PAUSE_S)
        finally:
            with self._lock:
                if self._current is current:
                    self._current = None
            await asyncio.to_thread(self._close, source, closed)
