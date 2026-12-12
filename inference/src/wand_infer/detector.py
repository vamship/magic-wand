"""The Detector: the library's tracker and segmenter, chained.

One call takes a frame and returns the tip detection, the motion reading and
what the segmenter reported. It opens no camera, starts no thread and draws
nothing, so the engine, the replay command and the tests all drive it
(``inference/docs/design.md`` section 4.7).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from wand_core.motion import Segmenter
from wand_core.settings import MotionSettings, VisionSettings
from wand_core.types import (
    Discard,
    Gesture,
    SegmenterState,
    TipDetection,
)
from wand_core.vision import Tracker


@dataclass(frozen=True)
class MotionReading:
    """What the live views need after every frame.

    ``horizontal`` and ``vertical`` are the tip's position as the camera saw
    it (fractions of the frame), or ``None`` when it was not found.
    """

    timestamp_s: float
    found: bool
    horizontal: float | None
    vertical: float | None
    speed: float
    moving: bool
    state: SegmenterState
    start_speed: float
    end_speed: float


@dataclass(frozen=True)
class DetectorOutput:
    detection: TipDetection
    reading: MotionReading
    gesture: Gesture | None = None
    discard: Discard | None = None


class Detector:
    """Finds the tip in frames and cuts its motion into gestures.

    In ``track`` mode (``detect`` false) the tip is found and its speed
    measured, but no gestures are reported.
    """

    def __init__(
        self,
        vision: VisionSettings,
        motion: MotionSettings,
        frame_size: tuple[int, int],
        detect: bool = True,
    ) -> None:
        self._tracker = Tracker(vision)
        self._segmenter = Segmenter(motion, frame_size=frame_size)
        self._segmenter.set_enabled(detect)

    @property
    def detect(self) -> bool:
        return self._segmenter.enabled

    @property
    def vision(self) -> VisionSettings:
        return self._tracker.settings

    @property
    def motion(self) -> MotionSettings:
        return self._segmenter.settings

    def set_detect(self, detect: bool) -> None:
        """Switch gesture reporting on (``detect``) or off (``track``)."""
        if detect != self._segmenter.enabled:
            self._segmenter.set_enabled(detect)

    def apply_vision(self, settings: VisionSettings) -> None:
        """Use new vision settings from the next frame."""
        self._tracker.settings = settings
        self._tracker.reset()

    def apply_motion(self, settings: MotionSettings) -> None:
        """Use new motion settings from the next frame."""
        self._segmenter.apply_settings(settings)

    def process(self, image: np.ndarray, timestamp_s: float) -> DetectorOutput:
        detection = self._tracker.process(image, timestamp_s)
        update = self._segmenter.update(detection)
        settings = self._segmenter.settings
        reading = MotionReading(
            timestamp_s=timestamp_s,
            found=detection.found,
            horizontal=detection.horizontal,
            vertical=detection.vertical,
            speed=update.speed,
            moving=update.moving,
            state=update.state,
            start_speed=settings.start_speed,
            end_speed=settings.end_speed,
        )
        result = update.result
        return DetectorOutput(
            detection,
            reading,
            gesture=result if isinstance(result, Gesture) else None,
            discard=result if isinstance(result, Discard) else None,
        )

    @property
    def mask(self) -> np.ndarray | None:
        """The detection mask of the last frame."""
        return self._tracker.last_mask
