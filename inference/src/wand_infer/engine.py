"""The Capture Engine: the camera, the frame loop and the live view.

One thread reads frames, runs the Detector on each, publishes the annotated
picture and the motion reading, and hands finished gestures and discards to
the components that need them (``inference/docs/design.md`` section 4.6).
Only the published picture is mirrored; positions reach the Detector as the
camera saw them.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

import cv2
import numpy as np

from wand_core.casing import to_camel
from wand_core.sources import CameraMode, FrameSource, FrameSourceError
from wand_core.types import Discard, Gesture, TipDetection
from wand_infer.detector import Detector, DetectorOutput, MotionReading
from wand_infer.state import ApplicationState, CameraState, Owner

logger = logging.getLogger(__name__)

VIEWS = ("camera", "mask")
NO_FRAME_TIMEOUT_S = 2.0
IDLE_SLEEP_S = 0.005
FPS_WINDOW = 30
FPS_REPORT_EVERY_S = 1.0

MOVING_COLOR = (80, 220, 120)  # BGR
IDLE_COLOR = (230, 230, 230)

MotionListener = Callable[[dict[str, Any]], None]
FrameHook = Callable[[DetectorOutput], "dict[str, Any] | None"]


class EngineError(RuntimeError):
    """The engine could not start; the message says why."""


class CaptureEngine:
    def __init__(
        self,
        state: ApplicationState,
        source: FrameSource,
        mirror: bool = True,
        detect: bool = False,
        device: str | None = None,
        index: int | None = None,
        requested: CameraMode | None = None,
        no_frame_timeout_s: float = NO_FRAME_TIMEOUT_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._state = state
        self._source = source
        self._mirror = mirror
        self._detect = detect
        self._device = device
        self._index = index
        self._requested = requested
        self._no_frame_timeout_s = no_frame_timeout_s
        self._clock = clock

        self.on_gesture: Callable[[Gesture], None] = lambda gesture: None
        self.on_discard: Callable[[Discard], None] = lambda discard: None
        self.on_failure: Callable[[str], None] = lambda reason: None
        self.frame_hook: FrameHook | None = None
        self._listeners: list[MotionListener] = []

        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()
        self._detector: Detector | None = None
        self._frame_size: tuple[int, int] = (0, 0)
        self._failure: str | None = None
        self._frame_count = 0

        self._condition = threading.Condition()
        self._camera_view: tuple[int, np.ndarray] | None = None
        self._mask: tuple[int, np.ndarray | None] | None = None
        self._raw: tuple[np.ndarray, float] | None = None

    # --- Control -------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def frame_count(self) -> int:
        """How many frames have been processed."""
        return self._frame_count

    @property
    def failure(self) -> str | None:
        return self._failure

    @property
    def frame_size(self) -> tuple[int, int]:
        return self._frame_size

    def add_motion_listener(self, listener: MotionListener) -> None:
        self._listeners.append(listener)

    def clear_hooks(self) -> None:
        """Forget the journey's listeners and callbacks; the loop goes on."""
        self._listeners.clear()
        self.frame_hook = None
        self.on_gesture = lambda gesture: None
        self.on_discard = lambda discard: None
        self._detect = False

    def set_detect(self, detect: bool) -> None:
        """Choose ``detect`` (cut gestures) or ``track`` mode.

        It takes effect between frames.
        """
        self._detect = detect

    def start(self) -> None:
        """Open the camera and start the loop.

        Raises ``EngineError`` with the reason if the camera cannot be
        opened.
        """
        if self.running:
            return
        try:
            self._source.open()
        except FrameSourceError as error:
            raise EngineError(str(error)) from error
        self._frame_size = self._source.frame_size
        actual = CameraMode(*self._frame_size, float(self._source.nominal_fps))
        self._state.update(
            Owner.CAPTURE_ENGINE,
            camera=CameraState(
                self._device, self._index, self._requested, actual
            ),
            fps=None,
        )
        settings = self._state.snapshot.settings
        self._detector = Detector(
            settings.vision, settings.motion, self._frame_size, self._detect
        )
        self._applied = (settings.vision, settings.motion)
        self._failure = None
        self._stopping.clear()
        self._thread = threading.Thread(
            target=self._loop, name="capture-engine", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop the loop, wait for it and close the camera."""
        self._stopping.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join()
        self._source.close()

    # --- The live view -------------------------------------------------------

    def wait_for_frame(
        self, view: str, after: int, timeout_s: float
    ) -> tuple[int, np.ndarray] | None:
        """The newest picture of ``view`` newer than ``after``, or ``None``."""
        if view not in VIEWS:
            raise ValueError(f"view must be one of {', '.join(VIEWS)}")
        with self._condition:
            self._condition.wait_for(
                lambda: self._number() > after or self._stopping.is_set(),
                timeout_s,
            )
            number = self._number()
            if number <= after:
                return None
            camera, mask = self._camera_view, self._mask
        if view == "camera":
            return camera
        image = mask[1] if mask else None
        if image is None:
            return number, np.zeros_like(camera[1])
        picture = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        return number, picture[:, ::-1].copy() if self._mirror else picture

    def _number(self) -> int:
        return self._camera_view[0] if self._camera_view else 0

    def latest_frame(self) -> tuple[np.ndarray, float] | None:
        """The newest raw frame (not mirrored, not annotated) and its time."""
        raw = self._raw
        if raw is None:
            return None
        return raw[0].copy(), raw[1]

    # --- The loop ------------------------------------------------------------

    def _loop(self) -> None:
        last_frame_at = self._clock()
        recent: deque[float] = deque(maxlen=FPS_WINDOW)
        last_report = float("-inf")
        try:
            while not self._stopping.is_set():
                frame = self._source.read()
                if frame is None:
                    if self._clock() - last_frame_at > self._no_frame_timeout_s:
                        self._fail(
                            "the camera stopped delivering frames "
                            f"({self._no_frame_timeout_s:g} s)"
                        )
                        return
                    time.sleep(IDLE_SLEEP_S)
                    continue
                last_frame_at = self._clock()
                self._process(frame.image, frame.timestamp_s)
                recent.append(frame.timestamp_s)
                if (
                    len(recent) > 1
                    and frame.timestamp_s - last_report >= FPS_REPORT_EVERY_S
                ):
                    last_report = frame.timestamp_s
                    span = recent[-1] - recent[0]
                    if span > 0:
                        self._state.update(
                            Owner.CAPTURE_ENGINE,
                            fps=round((len(recent) - 1) / span, 1),
                        )
        except FrameSourceError as error:
            self._fail(str(error))
        except Exception as error:  # noqa: BLE001 - the loop must end cleanly
            logger.exception("the capture loop failed")
            self._fail(f"{type(error).__name__}: {error}")

    def _fail(self, reason: str) -> None:
        self._failure = reason
        self._stopping.set()
        try:
            self.on_failure(reason)
        except Exception:  # noqa: BLE001
            logger.exception("the failure callback failed")

    def _process(self, image: np.ndarray, timestamp_s: float) -> None:
        detector = self._detector
        self._apply_changes(detector)
        output = detector.process(image, timestamp_s)
        extra = self.frame_hook(output) if self.frame_hook else None
        self._publish(image, timestamp_s, output, extra)
        if output.gesture is not None:
            self.on_gesture(output.gesture)
        if output.discard is not None:
            self.on_discard(output.discard)

    def _apply_changes(self, detector: Detector) -> None:
        settings = self._state.snapshot.settings
        if settings.vision != self._applied[0]:
            detector.apply_vision(settings.vision)
        if settings.motion != self._applied[1]:
            detector.apply_motion(settings.motion)
        self._applied = (settings.vision, settings.motion)
        detector.set_detect(self._detect)

    def _publish(
        self,
        image: np.ndarray,
        timestamp_s: float,
        output: DetectorOutput,
        extra: dict[str, Any] | None,
    ) -> None:
        self._raw = (image, timestamp_s)
        picture = self._annotate(image, output)
        if self._mirror:
            picture = picture[:, ::-1].copy()
        mask = self._detector.mask
        self._frame_count += 1
        with self._condition:
            self._camera_view = (self._frame_count, picture)
            self._mask = (self._frame_count, mask)
            self._condition.notify_all()
        reading = self._reading_data(output.reading, output.detection, extra)
        for listener in self._listeners:
            try:
                listener(reading)
            except Exception:  # noqa: BLE001
                logger.exception("a motion listener failed")

    def _annotate(self, image: np.ndarray, output: DetectorOutput):
        picture = image.copy()
        detection = output.detection
        if detection.found:
            height, width = picture.shape[:2]
            color = MOVING_COLOR if output.reading.moving else IDLE_COLOR
            cv2.circle(
                picture,
                (
                    round(detection.horizontal * width),
                    round(detection.vertical * height),
                ),
                max(6, round((detection.radius or 0.04) * height * 1.4)),
                color,
                2,
                cv2.LINE_AA,
            )
        return picture

    def _reading_data(
        self,
        reading: MotionReading,
        detection: TipDetection,
        extra: dict[str, Any] | None,
    ) -> dict[str, Any]:
        horizontal = reading.horizontal
        if horizontal is not None and self._mirror:
            horizontal = 1.0 - horizontal
        data = {
            to_camel(name): value
            for name, value in {
                "timestamp_s": reading.timestamp_s,
                "found": reading.found,
                "x": horizontal,
                "y": reading.vertical,
                "speed": round(reading.speed, 4),
                "moving": reading.moving,
                "state": reading.state.value,
                "start_speed": reading.start_speed,
                "end_speed": reading.end_speed,
            }.items()
        }
        if extra:
            data.update(extra)
        return data
