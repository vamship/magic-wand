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

import logging
import math
from collections import deque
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

logger = logging.getLogger(__name__)

STILL_ON_TARGET_FH = 0.12  # frame-heights
FOLLOW_ON_TARGET_FH = 0.35  # generous: the tip need not be exact
STILL_HOLD_S = 3.0
STILL_LOSS_S = 0.5  # off the orb for longer than this restarts the hold
NOT_FOUND_S = 2.0
READY_S = 2.5  # the orb waits before it starts to move
MOVE_S = 14.0  # the orb moves for this long in all, over two lines
LEG_S = MOVE_S / 2.0  # each line is followed for half of it
PAUSE_S = 3.5  # between the lines, time to move the wand across
GLIDE_S = 1.5  # at the start of the pause the orb glides to the middle
FOLLOW_S = MOVE_S + PAUSE_S
FOLLOW_MIN_ON_TARGET = 0.4
START_SPEED = 0.2  # frame-heights per second
END_SPEED = 0.8
GET_READY = "Get ready. Follow the orb with your wand along the line."
BOND_MESSAGE = "Hold your wand where I can see it."
BOND_HOLD_S = 2.0
BOND_RATIO = 0.9
BOND_MIN_FRAMES = 10
STROKE_PERIOD_S = 2.0
STROKE_DEPTH = 0.3  # the speed swings by this fraction, so there are strokes
CENTER = (0.5, 0.5)
STEADINESS_SCALE = 0.25  # idle speed that gives a steadiness of 0
SWIFTNESS_SCALE = 2.0  # typical gesture speed that gives a swiftness of 1
LINE_FROM = 0.14  # the lines run from here to 1 minus here
LINE_TO = 1.0 - LINE_FROM
TIME_STEP_S = 0.002


def legs(aspect_ratio: float) -> list[dict[str, float]]:
    """The two lines the orb travels, in view coordinates: from side to
    side through the middle, then up and down through the middle."""
    return [
        {"x0": LINE_FROM, "y0": CENTER[1], "x1": LINE_TO, "y1": CENTER[1]},
        {"x0": CENTER[0], "y0": LINE_FROM, "x1": CENTER[0], "y1": LINE_TO},
    ]


def _line_length(leg: dict[str, float], aspect_ratio: float) -> float:
    """The length of a line in frame-heights."""
    return math.hypot(
        (leg["x1"] - leg["x0"]) * aspect_ratio, leg["y1"] - leg["y0"]
    )


def orb_speed(seconds: float) -> float:
    """The orb's speed along its path, in frame-heights per second, after
    ``seconds`` of moving (not counting the pause)."""
    progress = min(max(seconds / MOVE_S, 0.0), 1.0)
    trend = START_SPEED + (END_SPEED - START_SPEED) * progress
    swing = 1.0 + STROKE_DEPTH * math.sin(
        2.0 * math.pi * seconds / STROKE_PERIOD_S
    )
    return trend * swing


class OrbPath:
    """Where the orb is, and on which line, at any time since the follow
    began: back and forth along the first line, a pause in the middle, then
    back and forth along the second, at the follow's speeds."""

    def __init__(self, aspect_ratio: float) -> None:
        self._legs = legs(aspect_ratio)
        self._lengths = [_line_length(g, aspect_ratio) for g in self._legs]
        moments = np.arange(0.0, MOVE_S + TIME_STEP_S, TIME_STEP_S)
        speeds = np.array([orb_speed(t) for t in moments])
        self._moments = moments
        self._distance = np.concatenate(
            [[0.0], np.cumsum((speeds[1:] + speeds[:-1]) / 2 * TIME_STEP_S)]
        )

    def leg(self, seconds: float) -> int:
        """0 for the side-to-side line, 1 for the up-and-down line (which
        is shown from the start of the pause)."""
        return 0 if seconds < LEG_S else 1

    def line(self, seconds: float) -> dict[str, float]:
        return self._legs[self.leg(seconds)]

    def pausing(self, seconds: float) -> bool:
        return LEG_S <= seconds < LEG_S + PAUSE_S

    def at(self, seconds: float) -> tuple[float, float]:
        seconds = min(max(seconds, 0.0), FOLLOW_S)
        if seconds < LEG_S:
            return self._on_leg(seconds, 0)
        if seconds < LEG_S + PAUSE_S:
            glide = min((seconds - LEG_S) / GLIDE_S, 1.0)
            x, y = self._on_leg(LEG_S, 0)
            return (
                x + (CENTER[0] - x) * glide,
                y + (CENTER[1] - y) * glide,
            )
        return self._on_leg(seconds - PAUSE_S, 1)

    def _on_leg(self, moving: float, leg: int) -> tuple[float, float]:
        """The orb ``moving`` seconds into the whole of the moving, on
        ``leg``: it starts in the middle of the line and goes back and forth."""
        start = LEG_S if leg else 0.0
        travelled = float(
            np.interp(moving, self._moments, self._distance)
            - np.interp(start, self._moments, self._distance)
        )
        length = self._lengths[leg]
        along = (length / 2.0 + travelled) % (2.0 * length)
        along = along if along <= length else 2.0 * length - along
        fraction = along / length
        line = self._legs[leg]
        return (
            line["x0"] + (line["x1"] - line["x0"]) * fraction,
            line["y0"] + (line["y1"] - line["y0"]) * fraction,
        )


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
        self._window: deque[tuple[float, bool]] = deque()

    def reset(self) -> None:
        """Forget everything, as before the stage was entered."""
        self._still = []
        self._reset()
        self._write(force=True)

    def start(self) -> None:
        """Begin the first step, repeat the step that could not finish, or,
        when the training is done, train again from the start."""
        if self._step in (TrainingStep.FOLLOW, TrainingStep.BOND):
            step = self._step
        else:
            step = TrainingStep.STILL
        self._begin(step)

    def _begin(self, step: TrainingStep) -> None:
        logger.info("training: %s", step.value)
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
        self._window.clear()
        self._message = {
            TrainingStep.STILL: (
                "Hold the tip of your wand on the orb, and keep it still."
            ),
            TrainingStep.FOLLOW: GET_READY,
            TrainingStep.BOND: BOND_MESSAGE,
        }[step]
        self._write(force=True)

    @property
    def step(self) -> TrainingStep:
        return self._step

    # --- Frames --------------------------------------------------------------

    def on_frame(self, detection: TipDetection) -> dict[str, Any] | None:
        """Take the next detection; returns the orb for the motion reading."""
        if self._step is TrainingStep.BOND:
            self._frame_bond(detection)
            return {"orb": None, "line": None}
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
        line = None
        if self._step is TrainingStep.FOLLOW and self._t0 is not None:
            elapsed = max(0.0, now - self._t0 - READY_S)
            line = self._path.line(elapsed)
        return self._orb_extra(orb, self._on_target, line)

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
            self._message = GET_READY

    def _frame_follow(self, detection: TipDetection, now: float) -> None:
        elapsed = now - self._t0 - READY_S
        if elapsed < 0:
            self._message = GET_READY
            return
        self._progress = min(elapsed / FOLLOW_S, 1.0)
        if self._path.pausing(elapsed):
            # Time to move the wand across: nothing is measured.
            self._message = (
                "Well followed. Now get ready to follow the orb up and down."
            )
            return
        self._message = (
            "Follow the orb from side to side along the line."
            if self._path.leg(elapsed) == 0
            else "Now follow the orb up and down along the line."
        )
        self._collected.append(detection)
        self._frames += 1
        self._on_target_frames += int(self._on_target)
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
        self._begin(TrainingStep.BOND)

    def _frame_bond(self, detection: TipDetection) -> None:
        """Hold the wand in view: found in 90% of frames for two seconds."""
        now = detection.timestamp_s
        if not self._window and not detection.found:
            self._progress = 0.0  # the hold begins when the tip is found
            self._write()
            return
        self._window.append((now, detection.found))
        # Keep the newest sample that is at least the hold old, so the span
        # can reach the full hold even when frames are not evenly spaced.
        while len(self._window) > 1 and now - self._window[1][0] >= BOND_HOLD_S:
            self._window.popleft()
        found = sum(1 for _, ok in self._window if ok)
        ratio = found / len(self._window)
        if len(self._window) >= BOND_MIN_FRAMES and ratio < BOND_RATIO:
            self._window.clear()
            self._progress = 0.0
            self._message = "I lost your wand. Hold it where I can see it."
            self._write()
            return
        span = now - self._window[0][0]
        self._progress = min(span / BOND_HOLD_S, 1.0)
        if self._progress >= 1.0 and ratio >= BOND_RATIO:
            logger.info("training: done")
            self._step = TrainingStep.DONE
            self._message = "Your training is complete."
            self._write(force=True)
        else:
            self._message = BOND_MESSAGE
            self._write()

    def _fail(self, kind: str, message: str) -> None:
        logger.warning("training: %s", message)
        self._failed = kind
        self._message = message
        self._on_target = False
        self._write(force=True)

    def _orb_extra(
        self,
        orb: tuple[float, float],
        glow: bool,
        line: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        return {
            "orb": {"x": round(orb[0], 4), "y": round(orb[1], 4), "glow": glow},
            "line": line,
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
