"""The Training Ground: motion calibration told as following an orb.

An orb rests, and the wizard holds the wand's tip on it (the idle
measurement). The orb then travels around the view, and the wizard follows
it (the moving measurement). The library's motion calibrator turns the two
measurements into motion settings (``inference/docs/design.md`` section 3.4).

The service works in frame time (the detections' timestamps), so tests need
no clock. Orb positions are in view coordinates, the picture the wizard
sees; the tip is flipped to them when the view is mirrored.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import numpy as np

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

STILL_ON_TARGET_FH = 0.12  # frame-heights
FOLLOW_ON_TARGET_FH = 0.15
STILL_HOLD_S = 3.0
STILL_LOSS_S = 0.5  # off the orb for longer than this restarts the hold
NOT_FOUND_S = 2.0
READY_S = 1.5  # the orb waits before it starts to move
FOLLOW_S = 14.0
FOLLOW_MIN_ON_TARGET = 0.6
START_SPEED = 0.3  # frame-heights per second
END_SPEED = 1.2
STROKE_PERIOD_S = 1.6
STROKE_DEPTH = 0.35  # the speed swings by this fraction, so there are strokes
CENTER = (0.5, 0.5)
STEADINESS_SCALE = 0.25  # idle speed that gives a steadiness of 0
SWIFTNESS_SCALE = 2.0  # typical gesture speed that gives a swiftness of 1
CURVE_SAMPLES = 4000
TIME_STEP_S = 0.002


def orb_curve(aspect_ratio: float) -> tuple[np.ndarray, np.ndarray]:
    """The closed path of the orb and the distance along it.

    A Lissajous figure over most of the view, in view coordinates. Returns
    the points (n, 2) and the cumulative arc length in frame-heights.
    """
    angle = np.linspace(0.0, 2.0 * math.pi, CURVE_SAMPLES)
    points = np.column_stack(
        [
            CENTER[0] + 0.36 * np.sin(2.0 * angle + math.pi / 2),
            CENTER[1] + 0.34 * np.sin(3.0 * angle),
        ]
    )
    steps = np.diff(points, axis=0)
    steps[:, 0] *= aspect_ratio
    lengths = np.concatenate([[0.0], np.cumsum(np.hypot(*steps.T))])
    return points, lengths


def orb_speed(seconds: float) -> float:
    """The orb's speed along its path, in frame-heights per second."""
    progress = min(max(seconds / FOLLOW_S, 0.0), 1.0)
    trend = START_SPEED + (END_SPEED - START_SPEED) * progress
    swing = 1.0 + STROKE_DEPTH * math.sin(
        2.0 * math.pi * seconds / STROKE_PERIOD_S
    )
    return trend * swing


class OrbPath:
    """Where the orb is, at any time since the follow began."""

    def __init__(self, aspect_ratio: float) -> None:
        self._points, self._lengths = orb_curve(aspect_ratio)
        moments = np.arange(0.0, FOLLOW_S + TIME_STEP_S, TIME_STEP_S)
        speeds = np.array([orb_speed(t) for t in moments])
        self._moments = moments
        self._distance = np.concatenate(
            [[0.0], np.cumsum((speeds[1:] + speeds[:-1]) / 2 * TIME_STEP_S)]
        )

    def at(self, seconds: float) -> tuple[float, float]:
        seconds = min(max(seconds, 0.0), FOLLOW_S)
        travelled = float(np.interp(seconds, self._moments, self._distance))
        along = travelled % float(self._lengths[-1])
        x = float(np.interp(along, self._lengths, self._points[:, 0]))
        y = float(np.interp(along, self._lengths, self._points[:, 1]))
        return x, y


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
        self._mirror = mirror
        self._path = OrbPath(aspect_ratio)
        self._still: list[TipDetection] = []
        self._reset()

    # --- Control -------------------------------------------------------------

    def _reset(self) -> None:
        self._step = TrainingStep.IDLE
        self._failed: str | None = None
        self._message = ""
        self._t0: float | None = None  # when the step began, in frame time
        self._collected: list[TipDetection] = []
        self._off_since: float | None = None
        self._last_found: float | None = None
        self._frames = 0
        self._on_target_frames = 0
        self._on_target = False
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
        """Begin the first step, or repeat the step that could not finish."""
        if self._step is TrainingStep.DONE:
            return
        step = (
            TrainingStep.FOLLOW
            if self._step is TrainingStep.FOLLOW
            else TrainingStep.STILL
        )
        self._begin(step)

    def _begin(self, step: TrainingStep) -> None:
        self._step = step
        self._failed = None
        self._t0 = None
        self._collected = []
        self._off_since = None
        self._last_found = None
        self._frames = 0
        self._on_target_frames = 0
        self._on_target = False
        self._progress = 0.0
        self._message = (
            "Hold the tip of your wand on the orb, and keep it still."
            if step is TrainingStep.STILL
            else "Get ready. Follow the orb with your wand."
        )
        self._write(force=True)

    @property
    def step(self) -> TrainingStep:
        return self._step

    # --- Frames --------------------------------------------------------------

    def on_frame(self, detection: TipDetection) -> dict[str, Any] | None:
        """Take the next detection; returns the orb for the motion reading."""
        if self._step not in (TrainingStep.STILL, TrainingStep.FOLLOW):
            return None
        if self._failed is not None:
            return self._orb_extra(CENTER, False)
        now = detection.timestamp_s
        if self._t0 is None:
            self._t0 = now
            self._last_found = now
        if detection.found:
            self._last_found = now
        elif now - self._last_found > NOT_FOUND_S:
            self._fail("not_found", "I cannot see your wand. Hold it up.")
            return self._orb_extra(CENTER, False)
        if self._step is TrainingStep.STILL:
            orb = CENTER
            self._on_target = self._near(detection, orb, STILL_ON_TARGET_FH)
            self._frame_still(detection, now)
        else:
            orb = self._follow_orb(now)
            self._on_target = self._near(detection, orb, FOLLOW_ON_TARGET_FH)
            self._frame_follow(detection, now)
        self._write()
        return self._orb_extra(orb, self._on_target)

    def _follow_orb(self, now: float) -> tuple[float, float]:
        elapsed = now - self._t0 - READY_S
        return self._path.at(elapsed) if elapsed > 0 else self._path.at(0.0)

    def _near(
        self, detection: TipDetection, orb: tuple[float, float], limit: float
    ) -> bool:
        if not detection.found:
            return False
        x = 1.0 - detection.horizontal if self._mirror else detection.horizontal
        return (
            math.hypot((x - orb[0]) * self._aspect, detection.vertical - orb[1])
            <= limit
        )

    def _frame_still(self, detection: TipDetection, now: float) -> None:
        if self._on_target:
            self._off_since = None
            self._collected.append(detection)
        else:
            if self._off_since is None:
                self._off_since = now
            if now - self._off_since > STILL_LOSS_S:
                self._collected = []
        held = (
            self._collected[-1].timestamp_s - self._collected[0].timestamp_s
            if len(self._collected) > 1
            else 0.0
        )
        self._progress = min(held / STILL_HOLD_S, 1.0)
        if held >= STILL_HOLD_S:
            self._still = self._collected
            self._begin(TrainingStep.FOLLOW)
            self._t0 = None
            self._message = "Well held. Now follow the orb with your wand."

    def _frame_follow(self, detection: TipDetection, now: float) -> None:
        elapsed = now - self._t0 - READY_S
        if elapsed < 0:
            self._message = "Get ready. Follow the orb with your wand."
            return
        self._message = "Follow the orb!"
        self._collected.append(detection)
        self._frames += 1
        self._on_target_frames += int(self._on_target)
        self._progress = min(elapsed / FOLLOW_S, 1.0)
        if elapsed >= FOLLOW_S:
            self._finish_follow()

    def _finish_follow(self) -> None:
        share = self._on_target_frames / max(self._frames, 1)
        if share < FOLLOW_MIN_ON_TARGET:
            self._fail(
                "escaped",
                "The orb escaped! Keep the tip of your wand on it.",
            )
            return
        try:
            result = calibrate_motion(
                self._still, self._collected, self._base, self._aspect
            )
        except MotionCalibrationError as error:
            self._fail("not_calibrated", str(error))
            return
        self._apply_motion(result.settings)
        self._steadiness = _clamp(1.0 - result.idle_ceiling / STEADINESS_SCALE)
        self._swiftness = _clamp(result.typical_gesture_speed / SWIFTNESS_SCALE)
        self._step = TrainingStep.DONE
        self._progress = 1.0
        self._on_target = False
        self._message = "Your training is complete."
        self._write(force=True)

    def _fail(self, kind: str, message: str) -> None:
        self._failed = kind
        self._message = message
        self._on_target = False
        self._write(force=True)

    def _orb_extra(
        self, orb: tuple[float, float], glow: bool
    ) -> dict[str, Any]:
        return {
            "orb": {"x": round(orb[0], 4), "y": round(orb[1], 4), "glow": glow}
        }

    # --- The state -----------------------------------------------------------

    def _write(self, force: bool = False) -> None:
        key = (
            self._step,
            round(self._progress, 2),
            self._on_target,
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
                on_target=self._on_target,
                message=self._message,
                failed=self._failed,
                steadiness=self._steadiness,
                swiftness=self._swiftness,
            ),
        )


def _clamp(value: float) -> float:
    return round(min(max(value, 0.0), 1.0), 3)
