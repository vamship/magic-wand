"""The Attunement: color calibration told as finding the wand's color.

After a countdown the view freezes. The wizard taps tiles of a frosted
picture to say which show the wand (five tiles, then it goes on by itself),
then tunes the result with five clicks that add the ball or drop another
region; the library's color calibrator derives the vision settings from all
of it. A meter with two parts (the wand found, the ball alone) shows how
good the calibration is (``inference/docs/design.md`` section 3.3).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable

import cv2
import numpy as np

from wand_core.calibration.color import (
    MIN_USABLE_SATURATION,
    MIN_USABLE_VALUE,
    ColorCalibration,
    ColorCalibrator,
    UnusableColorError,
)
from wand_core.settings import VisionSettings
from wand_core.types import TipDetection
from wand_infer.state import (
    ApplicationState,
    AttunementPhase,
    AttunementState,
    Owner,
)

logger = logging.getLogger(__name__)

COUNTDOWN_S = 3.0
PICKS_NEEDED = 5  # tiles with a usable color, to find the wand
CLICKS_NEEDED = 5  # tuning clicks, to be alone
UNFINISHED_ALONE = 0.8  # the most Alone can be while a region is marked

FOUND_SHARE = 0.5
ALONE_SHARE = 0.5

HINT_HUE_FACTOR = 1.5  # a hinted tile's hue may be this far off, in margins
HINT_LOOSEN = 0.7  # and its saturation and brightness this much lower
MIN_TILE = 0.01  # of the picture's height
MAX_TILE = 0.25

WAND_TINT = (60, 220, 90)  # BGR, over what is taken for the wand
OTHER_TINT = (60, 60, 230)  # BGR, over every other region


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
        self._result: ColorCalibration | None = None
        self._picks = 0
        self._clicks = 0
        self._places: set[tuple[float, ...]] = set()
        self._ignored_before = 0
        self._inseparable = False
        self._guidance = ""
        self._revision = 0
        self._logged: AttunementPhase | None = None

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

    def _forget(self) -> None:
        self._calibrator = ColorCalibrator(self._base)
        self._frozen = None
        self._result = None
        self._picks = 0
        self._clicks = 0
        self._places = set()
        self._ignored_before = 0
        self._inseparable = False

    def pose(self) -> None:
        """Start (or start again) with the countdown; discards the picks."""
        self._forget()
        self._apply_vision(self._base)
        self._phase = AttunementPhase.POSE
        self._ends_at = self._clock() + COUNTDOWN_S
        self._guidance = "Hold your wand up where I can see it."
        self._revision += 1
        self._write()

    def reset(self) -> None:
        """Forget everything, as before the stage was entered."""
        self._forget()
        self._phase = AttunementPhase.IDLE
        self._ends_at = None
        self._guidance = ""
        self._revision += 1
        self._write()

    # --- Picks and clicks ----------------------------------------------------

    def pick(self, tiles: list[tuple[float, float, float, float]]) -> None:
        """Tiles (x0, y0, x1, y1, view fractions) that show the wand."""
        self._require_frozen()
        rects = [self._camera_rect(t) for t in tiles]
        try:
            result = self._calibrator.add_patches(self._frozen, rects)
        except UnusableColorError:
            self._ignored_before += len(rects)  # the calibrator counted them
            self._guidance = (
                "Those tiles have no color I can follow. "
                "Pick the tiles that show your wand."
            )
            self._write()
            return
        fresh = {tuple(round(v, 4) for v in r) for r in rects} - self._places
        self._places |= fresh
        unusable = result.ignored_patches - self._ignored_before
        self._ignored_before = result.ignored_patches
        self._picks = max(0, self._picks + len(fresh) - unusable)
        self._take(result)

    def click(self, horizontal: float, vertical: float) -> None:
        """A click on the ball: adds to the calibration."""
        self._require_tuning()
        point = self._camera_point(horizontal, vertical)
        try:
            result = self._calibrator.add_clicks(self._frozen, [point])
        except UnusableColorError:
            self._guidance = (
                "That spot has no color I can follow. Click on the ball itself."
            )
            self._write()
            return
        self._clicks += 1
        self._take(result)

    def click_auto(self, horizontal: float, vertical: float) -> str:
        """A click on the tuned picture: on a region marked as another
        thing it excludes that region, anywhere else it adds to the wand.
        Returns which it was, ``exclude`` or ``include``."""
        self._require_tuning()
        result = self._result
        if result is not None and result.labels is not None:
            x, y = self._camera_point(horizontal, vertical)
            height, width = result.labels.shape
            label = int(
                result.labels[
                    min(height - 1, int(y * height)),
                    min(width - 1, int(x * width)),
                ]
            )
            region = next((r for r in result.regions if r.label == label), None)
            if label and region is not None and not region.wand:
                self.exclude(horizontal, vertical)
                return "exclude"
        self.click(horizontal, vertical)
        return "include"

    def exclude(self, horizontal: float, vertical: float) -> None:
        """A click on a region that is not the wand: narrows the ranges."""
        self._require_tuning()
        point = self._camera_point(horizontal, vertical)
        result = self._calibrator.add_exclusions(self._frozen, [point])
        self._clicks += 1
        self._take(result)

    def _require_tuning(self) -> None:
        if self._phase is not AttunementPhase.TUNE:
            raise AttunementError("find the wand's color first")

    def _require_frozen(self) -> None:
        if self._phase not in (AttunementPhase.FIND, AttunementPhase.TUNE):
            raise AttunementError("the picture is not ready to work on")
        if self._frozen is None:
            raise AttunementError("the view is not frozen; pose first")

    def _camera_point(self, horizontal: float, vertical: float):
        if not (0.0 <= horizontal <= 1.0 and 0.0 <= vertical <= 1.0):
            raise ValueError("a click is a fraction of the picture, 0 to 1")
        return (1.0 - horizontal if self._mirror else horizontal, vertical)

    def _camera_rect(self, tile):
        x0, y0, x1, y1 = tile
        if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
            raise ValueError("a tile is a rectangle inside the picture")
        if self._mirror:
            x0, x1 = 1.0 - x1, 1.0 - x0
        return (x0, y0, x1, y1)

    def _take(self, result: ColorCalibration) -> None:
        self._result = result
        self._apply_vision(result.settings)
        self._inseparable = bool(result.not_separable)
        if self._phase is AttunementPhase.FIND and self._found >= 1.0:
            self._phase = AttunementPhase.TUNE
        if self._phase is AttunementPhase.TUNE and self._alone >= 1.0:
            self._phase = AttunementPhase.DONE
        self._guidance = self._guidance_for(result)
        self._revision += 1
        self._write()

    @property
    def _found(self) -> float:
        return min(self._picks / PICKS_NEEDED, 1.0)

    @property
    def _alone(self) -> float:
        result = self._result
        if result is None or self._phase is AttunementPhase.FIND:
            return 0.0
        share = min(self._clicks / CLICKS_NEEDED, 1.0)
        wand_regions = sum(1 for r in result.regions if r.wand)
        clean = (
            result.detection.found
            and wand_regions > 0
            and result.other_regions == 0
            and not self._inseparable
        )
        return share if clean else min(share, UNFINISHED_ALONE)

    def _guidance_for(self, result: ColorCalibration) -> str:
        if self._phase is AttunementPhase.DONE:
            return "Your wand is attuned."
        if self._phase is AttunementPhase.FIND:
            return "Keep tapping the tiles that show your wand."
        if self._inseparable:
            return (
                "Something else shines just like your wand in this light. "
                "Pose again, against another background."
            )
        if result.other_regions:
            return (
                "Something else here shines like your wand (in red). Click "
                "it to tell me it is not your wand."
            )
        if not result.detection.found:
            return "I cannot see a wand there yet. Pick more of its tiles."
        return "Click on your wand to make sure I have it."

    # --- Frames --------------------------------------------------------------

    def on_frame(self, detection: TipDetection) -> None:
        """Take the next live detection (called for every frame)."""
        if self._phase is AttunementPhase.POSE:
            self._tick_pose()

    def _tick_pose(self) -> None:
        if self._ends_at is None or self._clock() < self._ends_at:
            return
        frame = self._get_frame()
        if frame is None:
            return
        self._frozen = frame[0]
        self._phase = AttunementPhase.FIND
        self._ends_at = None
        self._guidance = (
            "Tap the tiles that show your wand. Drag to pick several."
        )
        self._revision += 1
        self._write()

    # --- Pictures ------------------------------------------------------------

    def frozen_image(self) -> np.ndarray | None:
        """The still picture as the wizard sees it (mirrored if the view is)."""
        if self._frozen is None:
            return None
        return self._shown(self._frozen)

    def mask_overlay(self) -> np.ndarray | None:
        """The still picture with the wand's regions green and the others
        red."""
        if self._frozen is None:
            return None
        picture = self._frozen.copy()
        result = self._result
        if result is not None and result.labels is not None:
            tinted = picture.copy()
            for region in result.regions:
                color = WAND_TINT if region.wand else OTHER_TINT
                tinted[result.labels == region.label] = color
            picture = cv2.addWeighted(tinted, 0.7, picture, 0.3, 0)
        return self._shown(picture)

    def hints(self, tile: float) -> dict:
        """The tiles of size ``tile`` (a fraction of the picture's height)
        whose average color is near the wand's starting color."""
        if not MIN_TILE <= tile <= MAX_TILE:
            raise ValueError("the tile size is out of range")
        if self._frozen is None:
            raise AttunementError("the view is not frozen; pose first")
        view = self._shown(self._frozen)
        height, width = view.shape[:2]
        rows = max(1, math.ceil(1.0 / tile))
        cols = max(1, math.ceil(width / (tile * height)))
        small = cv2.resize(view, (cols, rows), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(float)
        base = self._base
        offset = (hsv[..., 0] - base.hue_center + 90) % 180 - 90
        near = (
            (np.abs(offset) <= base.hue_half_width * HINT_HUE_FACTOR)
            & (
                hsv[..., 1]
                >= max(MIN_USABLE_SATURATION, base.sat_min * HINT_LOOSEN)
            )
            & (hsv[..., 2] >= max(MIN_USABLE_VALUE, base.val_min * HINT_LOOSEN))
        )
        ys, xs = np.nonzero(near)
        return {
            "columns": cols,
            "rows": rows,
            "tiles": [[int(x), int(y)] for x, y in zip(xs, ys)],
        }

    def _shown(self, picture: np.ndarray) -> np.ndarray:
        return picture[:, ::-1].copy() if self._mirror else picture.copy()

    # --- The state -----------------------------------------------------------

    def _write(self) -> None:
        if self._phase is not self._logged:
            self._logged = self._phase
            logger.info("attunement: %s", self._phase.value)
        found = self._found
        alone = 1.0 if self._phase is AttunementPhase.DONE else self._alone
        meter = round(FOUND_SHARE * found + ALONE_SHARE * alone, 4)
        result = self._result
        self._state.update(
            Owner.INDUCTION_SERVICE,
            attunement=AttunementState(
                phase=self._phase,
                countdown_ends_at=self._ends_at,
                picks=self._picks,
                found_part=round(found, 4),
                alone_part=round(alone, 4),
                meter=meter,
                other_regions=result.other_regions if result else 0,
                guidance=self._guidance,
                mask_revision=self._revision,
            ),
        )
