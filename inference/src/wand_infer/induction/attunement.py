"""The Attunement: color calibration told as a game.

The wizard poses, the view freezes, and clicks on the ball; the library's
color calibrator derives the vision settings from the clicks. A meter with
three parts (clicks, a clean ball, a steady detection on live video) shows
how good the calibration is (``inference/docs/design.md`` section 3.3).
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable

import cv2
import numpy as np

from wand_core.calibration.color import ColorCalibrator, UnusableColorError
from wand_core.settings import VisionSettings
from wand_core.types import TipDetection
from wand_infer.state import (
    ApplicationState,
    AttunementPhase,
    AttunementState,
    Owner,
)

COUNTDOWN_S = 3.0
CLICKS_NEEDED = 5
STEADY_WINDOW_S = 2.0
STEADY_RATIO = 0.9
MIN_JUDGED_FRAMES = 10

CLICKS_SHARE = 0.4
CLEAN_SHARE = 0.3
STEADY_SHARE = 0.3

MASK_TINT = (60, 220, 90)  # BGR, drawn over what is taken for the wand


class AttunementError(RuntimeError):
    """A request that does not fit the phase."""


class Attunement:
    def __init__(
        self,
        state: ApplicationState,
        base: VisionSettings,
        get_frame: Callable[[], tuple[np.ndarray, float] | None],
        apply_vision: Callable[[VisionSettings], None],
        mirror: bool = True,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._state = state
        self._base = base
        self._get_frame = get_frame
        self._apply_vision = apply_vision
        self._mirror = mirror
        self._clock = clock
        self._calibrator = ColorCalibrator(base)
        self._phase = AttunementPhase.IDLE
        self._ends_at: float | None = None
        self._frozen: np.ndarray | None = None
        self._mask: np.ndarray | None = None
        self._clicks = 0
        self._other_regions = 0
        self._clean = False
        self._window: deque[tuple[float, bool]] = deque()
        self._steady = 0.0
        self._guidance = ""
        self._revision = 0

    @property
    def phase(self) -> AttunementPhase:
        return self._phase

    @property
    def done(self) -> bool:
        return self._phase is AttunementPhase.DONE

    # --- Control -------------------------------------------------------------

    def set_base(self, base: VisionSettings) -> None:
        """Start from other vision settings (after another wand is chosen)."""
        self._base = base
        self._calibrator = ColorCalibrator(base)

    def pose(self) -> None:
        """Start (or start again) with the countdown; discards the clicks."""
        self._calibrator = ColorCalibrator(self._base)
        self._frozen = None
        self._mask = None
        self._clicks = 0
        self._other_regions = 0
        self._clean = False
        self._reset_steady()
        self._apply_vision(self._base)
        self._phase = AttunementPhase.POSE
        self._ends_at = self._clock() + COUNTDOWN_S
        self._guidance = "Hold your wand up where I can see it."
        self._revision += 1
        self._write()

    def reset(self) -> None:
        """Forget everything, as before the stage was entered."""
        self._phase = AttunementPhase.IDLE
        self._ends_at = None
        self._frozen = self._mask = None
        self._clicks = 0
        self._other_regions = 0
        self._clean = False
        self._reset_steady()
        self._guidance = ""
        self._revision += 1
        self._write()

    def click(self, horizontal: float, vertical: float) -> None:
        """A click on the frozen picture, in view coordinates."""
        if self._phase not in (
            AttunementPhase.CLICKING,
            AttunementPhase.VERIFY,
        ):
            raise AttunementError("the view is not frozen; pose first")
        if self._frozen is None:
            raise AttunementError("the view is not frozen; pose first")
        if not (0.0 <= horizontal <= 1.0 and 0.0 <= vertical <= 1.0):
            raise ValueError("a click is a fraction of the picture, 0 to 1")
        camera_x = 1.0 - horizontal if self._mirror else horizontal
        try:
            result = self._calibrator.add_clicks(
                self._frozen, [(camera_x, vertical)]
            )
        except UnusableColorError:
            self._guidance = (
                "That spot has no color I can follow. Click on the ball itself."
            )
            self._write()
            return
        self._clicks += 1
        self._mask = result.mask
        self._other_regions = result.other_regions
        self._clean = result.detection.found and result.other_regions == 0
        self._apply_vision(result.settings)
        self._reset_steady()
        self._phase = AttunementPhase.CLICKING
        if self._clicks >= CLICKS_NEEDED and self._clean:
            self._phase = AttunementPhase.VERIFY
        self._guidance = self._guidance_for_clicks(result.detection.found)
        self._revision += 1
        self._write()

    # --- Frames --------------------------------------------------------------

    def on_frame(self, detection: TipDetection) -> None:
        """Take the next live detection (called for every frame)."""
        if self._phase is AttunementPhase.POSE:
            self._tick_pose()
        elif self._phase is AttunementPhase.VERIFY:
            self._tick_verify(detection)

    def _tick_pose(self) -> None:
        if self._ends_at is None or self._clock() < self._ends_at:
            return
        frame = self._get_frame()
        if frame is None:
            return
        self._frozen = frame[0]
        self._phase = AttunementPhase.CLICKING
        self._ends_at = None
        self._guidance = (
            f"Click on the ball of your wand, {CLICKS_NEEDED} times or more."
        )
        self._revision += 1
        self._write()

    def _tick_verify(self, detection: TipDetection) -> None:
        now = detection.timestamp_s
        self._window.append((now, detection.found))
        # Keep the newest sample that is at least the window old, so the
        # span can reach the full window even when frames do not fall
        # exactly two seconds apart.
        while (
            len(self._window) > 1
            and now - self._window[1][0] >= STEADY_WINDOW_S
        ):
            self._window.popleft()
        found = sum(1 for _, ok in self._window if ok)
        ratio = found / len(self._window)
        if len(self._window) >= MIN_JUDGED_FRAMES and ratio < STEADY_RATIO:
            self._reset_steady()
            self._guidance = "I lost your wand. Hold it where I can see it."
            self._write()
            return
        span = now - self._window[0][0]
        self._steady = min(span / STEADY_WINDOW_S, 1.0)
        if self._steady >= 1.0 and ratio >= STEADY_RATIO:
            self._phase = AttunementPhase.DONE
            self._guidance = "Your wand is attuned."
        else:
            self._guidance = "Now wave your wand gently so I can follow it."
        self._write()

    def _reset_steady(self) -> None:
        self._window.clear()
        self._steady = 0.0

    # --- Pictures ------------------------------------------------------------

    def frozen_image(self) -> np.ndarray | None:
        """The frozen frame as the wizard sees it (mirrored if the view is)."""
        if self._frozen is None:
            return None
        return self._shown(self._frozen)

    def mask_overlay(self) -> np.ndarray | None:
        """The frozen frame with what is taken for the wand tinted."""
        if self._frozen is None:
            return None
        picture = self._frozen.copy()
        if self._mask is not None:
            tinted = picture.copy()
            tinted[self._mask > 0] = MASK_TINT
            picture = cv2.addWeighted(tinted, 0.7, picture, 0.3, 0)
        return self._shown(picture)

    def _shown(self, picture: np.ndarray) -> np.ndarray:
        return picture[:, ::-1].copy() if self._mirror else picture.copy()

    # --- The state -----------------------------------------------------------

    def _guidance_for_clicks(self, found: bool) -> str:
        if self._other_regions:
            return (
                "Something else here shines like your wand. Click a more "
                "distinctive part of the ball, or pose again against "
                "another background."
            )
        if not found:
            return "I cannot see a wand there yet. Click on the ball itself."
        if self._clicks < CLICKS_NEEDED:
            more = CLICKS_NEEDED - self._clicks
            return f"Good. {more} more click{'s' if more > 1 else ''}, please."
        return "Now wave your wand gently so I can follow it."

    @property
    def meter(self) -> float:
        return round(
            CLICKS_SHARE * self._clicks_part
            + CLEAN_SHARE * float(self._clean)
            + STEADY_SHARE * self._steady,
            4,
        )

    @property
    def _clicks_part(self) -> float:
        return min(self._clicks / CLICKS_NEEDED, 1.0)

    def _write(self) -> None:
        phase = self._phase
        meter = 1.0 if phase is AttunementPhase.DONE else self.meter
        self._state.update(
            Owner.INDUCTION_SERVICE,
            attunement=AttunementState(
                phase=phase,
                countdown_ends_at=self._ends_at,
                clicks=self._clicks,
                clicks_part=round(self._clicks_part, 4),
                clean_part=1.0 if self._clean else 0.0,
                steady_part=round(self._steady, 4),
                meter=meter,
                other_regions=self._other_regions,
                guidance=self._guidance,
                mask_revision=self._revision,
            ),
        )
