"""Color calibrator: vision settings from clicks on the wand tip.

The user clicks on the ball in a frame. For each click the calibrator takes
the pixels in a small disc, finds the typical color (a circular average for
hue, which wraps around) and its spread, and sets each range to the typical
value plus a margin proportional to the spread. A minimum margin lets very
uniform patches tolerate lighting changes. More clicks add samples and widen
the ranges (``lib/docs/design.md`` section 7).

The result is checked by running the tracker, so it is what the live view
will show.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from wand_core.settings import VisionSettings
from wand_core.types import TipDetection
from wand_core.vision.tracker import Tracker, smooth

DEFAULT_TOLERANCE = 2.5  # margin = tolerance x spread
MIN_HUE_MARGIN = 8  # OpenCV hue units (0 to 179)
MIN_SV_MARGIN = 40  # saturation and brightness (0 to 255)
DISC_RADIUS = 0.01  # of the frame height, at least MIN_DISC_RADIUS pixels
MIN_DISC_RADIUS = 3
MIN_USABLE_SATURATION = 40  # below this the color is gray or white
MIN_USABLE_VALUE = 50  # below this the color is black
HUE_UNITS = 180  # hue is an angle of 2 degrees per unit
MIN_PATCH_USABLE = 0.25  # share of a patch's pixels that must have a color
MIN_COVERAGE = 0.9  # share of the wand's samples the ranges must keep
SCALES = tuple(round(1.0 - 0.1 * i, 2) for i in range(9))  # 1.0 to 0.2


class UnusableColorError(ValueError):
    """The clicked spot has no color to calibrate on (black, gray, white)."""


@dataclass(frozen=True)
class Region:
    """A region of the mask: its center and area (fractions of the frame),
    and whether it holds a pick of the wand."""

    horizontal: float
    vertical: float
    area: float
    wand: bool
    label: int = 0  # its number in ``ColorCalibration.labels``


@dataclass(frozen=True)
class ColorCalibration:
    """The result of a calibration run.

    ``other_regions`` is how many regions the mask marks besides the clicked
    ones, so the user can tighten the tolerance or click a more distinctive
    spot.
    """

    settings: VisionSettings
    mask: np.ndarray
    detection: TipDetection
    other_regions: int
    sample_count: int
    regions: tuple[Region, ...] = ()
    not_separable: tuple[tuple[float, float], ...] = ()
    ignored_patches: int = 0
    labels: np.ndarray | None = None  # region number of each pixel, 0 = none


class ColorCalibrator:
    """Collects color samples from clicks and derives vision settings."""

    def __init__(
        self,
        base: VisionSettings | None = None,
        tolerance: float = DEFAULT_TOLERANCE,
    ) -> None:
        self.base = base or VisionSettings()
        self.tolerance = tolerance
        self.reset()

    def reset(self) -> None:
        """Forget every click."""
        self._samples = np.empty((0, 3), dtype=np.float64)  # h, s, v
        self._clicks: list[tuple[float, float]] = []  # fractions
        self._patches: list[tuple[float, float, float, float]] = []
        self._excluded: list[tuple[tuple[float, float], np.ndarray]] = []
        self._ignored_patches = 0
        self._last_labels: np.ndarray | None = None

    @property
    def sample_count(self) -> int:
        return len(self._samples)

    def add_clicks(
        self,
        frame: np.ndarray,
        points: list[tuple[float, float]],
        timestamp_s: float = 0.0,
    ) -> ColorCalibration:
        """Add the colors around clicked points (fractions of the frame).

        If any point has no usable color, nothing is added and
        ``UnusableColorError`` is raised.
        """
        if not points:
            raise ValueError("at least one point is needed")
        smoothed = smooth(frame, self.base.blur_size)
        hsv = cv2.cvtColor(smoothed, cv2.COLOR_BGR2HSV)
        gathered = [_disc_pixels(hsv, point) for point in points]
        for point, pixels in zip(points, gathered):
            _require_usable(point, pixels)
        self._samples = np.vstack([self._samples, *gathered])
        self._clicks.extend(points)
        return self.calibrate(frame, timestamp_s=timestamp_s)

    def add_patches(
        self,
        frame: np.ndarray,
        rects: list[tuple[float, float, float, float]],
        timestamp_s: float = 0.0,
    ) -> ColorCalibration:
        """Add the colors of rectangles (x0, y0, x1, y1, fractions).

        Every pixel of a rectangle that has a usable color is a sample, so a
        tile that holds a ball's highlight, body or shadow adds all of them.
        A rectangle with too few usable pixels adds nothing and is counted in
        ``ignored_patches``; if none of them is usable,
        ``UnusableColorError`` is raised.
        """
        if not rects:
            raise ValueError("at least one patch is needed")
        smoothed = smooth(frame, self.base.blur_size)
        hsv = cv2.cvtColor(smoothed, cv2.COLOR_BGR2HSV)
        gathered, kept = [], []
        for rect in rects:
            pixels = _patch_pixels(hsv, rect)
            if pixels is None:
                self._ignored_patches += 1
                continue
            gathered.append(pixels)
            kept.append(rect)
        if not gathered:
            raise UnusableColorError(
                "those tiles are gray, white or too dark to have a color; "
                "pick tiles of the wand"
            )
        self._samples = np.vstack([self._samples, *gathered])
        self._patches.extend(kept)
        return self.calibrate(frame, timestamp_s=timestamp_s)

    def add_exclusions(
        self,
        frame: np.ndarray,
        points: list[tuple[float, float]],
        timestamp_s: float = 0.0,
    ) -> ColorCalibration:
        """Say that the regions at these points are not the wand.

        The ranges are narrowed until the color there is outside them, if
        that can be done without losing the wand's samples; otherwise the
        point is reported in ``not_separable`` and the ranges do not change.
        """
        if not points:
            raise ValueError("at least one point is needed")
        smoothed = smooth(frame, self.base.blur_size)
        hsv = cv2.cvtColor(smoothed, cv2.COLOR_BGR2HSV)
        for point in points:
            pixels = _disc_pixels(hsv, point)
            self._excluded.append((point, _typical_color(pixels)))
        return self.calibrate(frame, timestamp_s=timestamp_s)

    def calibrate(
        self,
        frame: np.ndarray,
        tolerance: float | None = None,
        timestamp_s: float = 0.0,
    ) -> ColorCalibration:
        """Derive settings from the samples so far and check them on ``frame``.

        Pass ``tolerance`` to change it for this and later runs without
        clicking again.
        """
        if tolerance is not None:
            self.tolerance = tolerance
        if not len(self._samples):
            raise ValueError("click on the wand tip first")
        settings, not_separable = self._derive()
        tracker = Tracker(settings)
        detection = tracker.process(frame, timestamp_s)
        mask = tracker.last_mask
        regions = self._regions(mask, settings)
        return ColorCalibration(
            settings=settings,
            mask=mask,
            detection=detection,
            other_regions=sum(1 for r in regions if not r.wand),
            sample_count=self.sample_count,
            regions=tuple(regions),
            not_separable=tuple(not_separable),
            ignored_patches=self._ignored_patches,
            labels=self._last_labels,
        )

    # --- Working out the ranges ------------------------------------------

    def _derive(
        self,
    ) -> tuple[VisionSettings, list[tuple[float, float]]]:
        """The settings from every sample and exclusion so far.

        Without exclusions this is the plain settings. With them, the margin
        scales that keep most of the wand's samples and leave the most
        excluded colors outside is chosen, each of hue, saturation and
        brightness shrunk on its own (the least shrinking on a tie), so the
        result does not depend on the order of the clicks.
        """
        if not self._excluded:
            return self._settings_from_samples(), []
        best, best_key = None, None
        for hue_scale in SCALES:
            for sat_scale in SCALES:
                for val_scale in SCALES:
                    scales = (hue_scale, sat_scale, val_scale)
                    settings = self._settings_from_samples(scales)
                    if self._coverage(settings) < MIN_COVERAGE:
                        continue
                    outside = [
                        point
                        for point, color in self._excluded
                        if not _inside(settings, color)
                    ]
                    key = (len(outside), sum(scales))
                    if best_key is None or key > best_key:
                        best, best_key = (settings, outside), key
        if best is None:
            return self._settings_from_samples(), [p for p, _ in self._excluded]
        settings, outside = best
        failed = [p for p, _ in self._excluded if p not in outside]
        return settings, failed

    def _coverage(self, settings: VisionSettings) -> float:
        hue, sat, val = self._samples.T
        offset = (hue - settings.hue_center + HUE_UNITS / 2) % HUE_UNITS
        offset -= HUE_UNITS / 2
        inside = (
            (np.abs(offset) <= settings.hue_half_width)
            & (sat >= settings.sat_min)
            & (sat <= settings.sat_max)
            & (val >= settings.val_min)
            & (val <= settings.val_max)
        )
        return float(inside.mean())

    def _settings_from_samples(
        self, scales: tuple[float, float, float] = (1.0, 1.0, 1.0)
    ) -> VisionSettings:
        hue_scale, sat_scale, val_scale = scales
        hue, sat, val = self._samples.T
        center, hue_spread = _circular_stats(hue)
        hue_margin = (
            max(self.tolerance * hue_spread, MIN_HUE_MARGIN) * hue_scale
        )
        sat_low, sat_high = _linear_range(sat, self.tolerance, sat_scale)
        val_low, val_high = _linear_range(val, self.tolerance, val_scale)
        return self.base.model_copy(
            update={
                "hue_center": int(round(center)) % HUE_UNITS,
                "hue_half_width": min(90, int(math.ceil(hue_margin))),
                "sat_min": sat_low,
                "sat_max": sat_high,
                "val_min": val_low,
                "val_max": val_high,
            }
        )

    def _regions(
        self, mask: np.ndarray, settings: VisionSettings
    ) -> list[Region]:
        """Marked regions big enough to matter, with those that hold a pick
        of the wand (a click, or part of a patch) flagged."""
        height, width = mask.shape
        count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)
        self._last_labels = labels
        wand = set()
        for horizontal, vertical in self._clicks:
            x = min(width - 1, int(horizontal * width))
            y = min(height - 1, int(vertical * height))
            if labels[y, x]:
                wand.add(int(labels[y, x]))
        for x0, y0, x1, y1 in self._patches:
            box = labels[
                int(y0 * height) : max(int(y1 * height), int(y0 * height) + 1),
                int(x0 * width) : max(int(x1 * width), int(x0 * width) + 1),
            ]
            wand.update(int(v) for v in np.unique(box) if v)
        minimum = settings.min_area * width * height
        return [
            Region(
                float(centroids[label][0] / width),
                float(centroids[label][1] / height),
                float(stats[label, cv2.CC_STAT_AREA] / (width * height)),
                label in wand,
                label,
            )
            for label in range(1, count)
            if label in wand or stats[label, cv2.CC_STAT_AREA] >= minimum
        ]


# --- Helpers ----------------------------------------------------------------


def _disc_pixels(hsv: np.ndarray, point: tuple[float, float]) -> np.ndarray:
    """The (h, s, v) of the pixels in a small disc around a point."""
    horizontal, vertical = point
    if not (0.0 <= horizontal <= 1.0 and 0.0 <= vertical <= 1.0):
        raise ValueError(f"point {point} is outside the frame")
    height, width = hsv.shape[:2]
    radius = max(MIN_DISC_RADIUS, round(DISC_RADIUS * height))
    cx = min(width - 1, int(horizontal * width))
    cy = min(height - 1, int(vertical * height))
    ys, xs = np.ogrid[:height, :width]
    inside = (xs - cx) ** 2 + (ys - cy) ** 2 <= radius**2
    return hsv[inside].astype(np.float64)


def _require_usable(point: tuple[float, float], pixels: np.ndarray) -> None:
    saturation = float(np.median(pixels[:, 1]))
    value = float(np.median(pixels[:, 2]))
    if value < MIN_USABLE_VALUE:
        raise UnusableColorError(
            f"the spot at {point} is too dark to have a color; "
            "click on the ball"
        )
    if saturation < MIN_USABLE_SATURATION:
        raise UnusableColorError(
            f"the spot at {point} is gray or white, with no color to "
            "calibrate on; click on the ball"
        )


def _circular_stats(hue: np.ndarray) -> tuple[float, float]:
    """Mean hue and its spread, treating hue as an angle that wraps."""
    angles = hue * (2 * math.pi / HUE_UNITS)
    mean_angle = math.atan2(np.sin(angles).mean(), np.cos(angles).mean())
    center = (mean_angle * HUE_UNITS / (2 * math.pi)) % HUE_UNITS
    # Each sample's signed distance from the mean, in -90..90.
    offset = (hue - center + HUE_UNITS / 2) % HUE_UNITS - HUE_UNITS / 2
    return center, float(offset.std())


def _linear_range(
    values: np.ndarray, tolerance: float, scale: float = 1.0
) -> tuple[int, int]:
    margin = max(tolerance * float(values.std()), MIN_SV_MARGIN) * scale
    mean = float(values.mean())
    return (
        max(0, int(math.floor(mean - margin))),
        min(255, int(math.ceil(mean + margin))),
    )


def _patch_pixels(
    hsv: np.ndarray, rect: tuple[float, float, float, float]
) -> np.ndarray | None:
    """The usable (h, s, v) of a rectangle, or ``None`` if too few have a
    color."""
    x0, y0, x1, y1 = rect
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        raise ValueError(f"patch {rect} is outside the frame")
    height, width = hsv.shape[:2]
    box = hsv[
        int(y0 * height) : max(int(y1 * height), int(y0 * height) + 1),
        int(x0 * width) : max(int(x1 * width), int(x0 * width) + 1),
    ].reshape(-1, 3)
    usable = (box[:, 1] >= MIN_USABLE_SATURATION) & (
        box[:, 2] >= MIN_USABLE_VALUE
    )
    if usable.mean() < MIN_PATCH_USABLE:
        return None
    return box[usable].astype(np.float64)


def _typical_color(pixels: np.ndarray) -> np.ndarray:
    center, _ = _circular_stats(pixels[:, 0])
    return np.array([center, pixels[:, 1].mean(), pixels[:, 2].mean()])


def _inside(settings: VisionSettings, color: np.ndarray) -> bool:
    """Whether an (h, s, v) color is inside the settings' ranges."""
    hue, sat, val = color
    offset = (hue - settings.hue_center + HUE_UNITS / 2) % HUE_UNITS
    offset -= HUE_UNITS / 2
    return bool(
        abs(offset) <= settings.hue_half_width
        and settings.sat_min <= sat <= settings.sat_max
        and settings.val_min <= val <= settings.val_max
    )
