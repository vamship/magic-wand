"""The Bonding: motion calibration from stillness and movement.

As in the data collection application, the wizard holds the wand still for a
few seconds, then moves it however they like for a few more. The library's
motion calibrator turns the two measurements into motion settings: what it
means to stay still and what it means to move
(``inference/docs/design.md`` section 3.4).

The service works in frame time (the detections' timestamps), so tests need
no clock.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from wand_core.calibration.motion import (
    MotionCalibrationError,
    calibrate_motion,
)
from wand_core.settings import MotionSettings
from wand_core.types import TipDetection
from wand_infer.state import (
    ApplicationState,
    Owner,
    TrainingState,
    TrainingStep,
)

logger = logging.getLogger(__name__)

STILL_S = 3.0  # how long the wand is held still
WAVE_S = 5.0  # how long it is moved
SETTLE_S = 0.5  # at the start of each, while the wizard gets ready
NOT_FOUND_S = 2.0
STEADINESS_SCALE = 0.25  # idle speed that gives a steadiness of 0
SWIFTNESS_SCALE = 2.0  # typical gesture speed that gives a swiftness of 1

STILL_MESSAGE = "Hold your wand still, where I can see it."
WAVE_MESSAGE = "Now move your wand any way you like."


class TrainingGround:
    def __init__(
        self,
        state: ApplicationState,
        base: MotionSettings,
        aspect_ratio: float,
        apply_motion: Callable[[MotionSettings], None],
        mirror: bool = True,
    ) -> None:
        self._state = state
        self._base = base
        self._aspect = aspect_ratio
        self._apply_motion = apply_motion
        self._still: list[TipDetection] = []
        self._reset()

    # --- Control -------------------------------------------------------------

    def _reset(self) -> None:
        self._step = TrainingStep.IDLE
        self._failed: str | None = None
        self._message = ""
        self._t0: float | None = None  # when the step began, in frame time
        self._collected: list[TipDetection] = []
        self._last_found: float | None = None
        self._seen = False
        self._progress = 0.0
        self._steadiness: float | None = None
        self._swiftness: float | None = None
        self._written: tuple | None = None

    def reset(self) -> None:
        """Forget everything, as before the stage was entered."""
        self._still = []
        self._reset()
        self._write(force=True)

    def start(self) -> None:
        """Begin, begin again after it is done, or repeat the step that
        could not finish."""
        if self._step is TrainingStep.WAVE:
            self._begin(TrainingStep.WAVE)
        else:
            self._begin(TrainingStep.STILL)

    def _begin(self, step: TrainingStep) -> None:
        logger.info("bonding: %s", step.value)
        self._step = step
        self._failed = None
        self._t0 = None
        self._collected = []
        self._last_found = None
        self._seen = False
        self._progress = 0.0
        self._message = (
            STILL_MESSAGE if step is TrainingStep.STILL else WAVE_MESSAGE
        )
        self._write(force=True)

    @property
    def step(self) -> TrainingStep:
        return self._step

    # --- Frames --------------------------------------------------------------

    def on_frame(self, detection: TipDetection) -> dict[str, Any] | None:
        """Take the next detection (called for every frame)."""
        if self._step not in (TrainingStep.STILL, TrainingStep.WAVE):
            return None
        if self._failed is not None:
            return None
        now = detection.timestamp_s
        if self._t0 is None:
            self._t0 = now
            self._last_found = now
        if detection.found:
            self._last_found = now
            self._seen = True
        elif now - self._last_found > NOT_FOUND_S:
            self._fail("not_found", "I cannot see your wand. Hold it up.")
            return None
        self._collected.append(detection)
        length = STILL_S if self._step is TrainingStep.STILL else WAVE_S
        elapsed = now - self._t0 - SETTLE_S
        self._progress = min(max(elapsed / length, 0.0), 1.0)
        if elapsed >= length:
            self._finish_step()
        else:
            self._write(seen=detection.found)
        return None

    def _finish_step(self) -> None:
        # The first moments are dropped: the wizard is still getting ready.
        start = self._collected[0].timestamp_s + SETTLE_S
        measured = [d for d in self._collected if d.timestamp_s >= start]
        if self._step is TrainingStep.STILL:
            self._still = measured
            self._begin(TrainingStep.WAVE)
            return
        try:
            result = calibrate_motion(
                self._still, measured, self._base, self._aspect
            )
        except MotionCalibrationError as error:
            self._fail("not_calibrated", str(error))
            return
        self._apply_motion(result.settings)
        self._steadiness = _clamp(1.0 - result.idle_ceiling / STEADINESS_SCALE)
        self._swiftness = _clamp(result.typical_gesture_speed / SWIFTNESS_SCALE)
        logger.info("bonding: done")
        self._step = TrainingStep.DONE
        self._progress = 1.0
        self._message = "Your wand is bonded."
        self._write(force=True)

    def _fail(self, kind: str, message: str) -> None:
        logger.warning("bonding: %s", message)
        self._failed = kind
        self._message = message
        self._write(force=True)

    # --- The state -----------------------------------------------------------

    def _write(self, force: bool = False, seen: bool = False) -> None:
        key = (
            self._step,
            round(self._progress, 2),
            seen,
            self._message,
            self._failed,
        )
        if not force and key == self._written:
            return
        self._written = key
        self._state.update(
            Owner.INDUCTION_SERVICE,
            training=TrainingState(
                step=self._step,
                progress=round(self._progress, 3),
                on_target=seen,
                message=self._message,
                failed=self._failed,
                steadiness=self._steadiness,
                swiftness=self._swiftness,
            ),
        )


def _clamp(value: float) -> float:
    return round(min(max(value, 0.0), 1.0), 3)
