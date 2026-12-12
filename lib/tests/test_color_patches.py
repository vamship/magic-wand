"""Patches and excluding clicks of the color calibrator (Lib section 7)."""

import cv2
import numpy as np
import pytest

from wand_core.calibration import ColorCalibrator, UnusableColorError
from wand_core.settings import VisionSettings
from wand_core.testing.synthetic import hsv_color

W, H = 640, 480
BALL = (0.5, 0.5)
RADIUS = 0.1  # of the frame height


def shaded_ball(hue=15, extras=()):
    """A gray frame with a shaded ball: highlight, body and shadow."""
    frame = np.full((H, W, 3), 110, np.uint8)
    cx, cy, r = BALL[0] * W, BALL[1] * H, RADIUS * H
    ys, xs = np.mgrid[0:H, 0:W]
    inside = np.hypot(xs - cx, ys - cy) <= r
    light = np.clip(
        1.0 - np.hypot(xs - (cx - r * 0.4), ys - (cy - r * 0.4)) / (r * 1.7),
        0,
        1,
    )
    hsv = np.zeros((H, W, 3), np.uint8)
    hsv[..., 0] = hue
    hsv[..., 1] = (120 + 100 * (1 - light)).clip(0, 255)  # paler highlight
    hsv[..., 2] = (110 + 130 * light).clip(0, 255)  # darker shadow
    ball = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    frame[inside] = ball[inside]
    for color, (x, y), radius in extras:
        cv2.circle(
            frame,
            (round(x * W), round(y * H)),
            round(radius * H),
            hsv_color(*color),
            -1,
        )
    return frame, inside


def tile(cx, cy, size=0.04):
    return (cx - size, cy - size, cx + size, cy + size)


# Tiles over the highlight, the body and the shadow of the ball.
TILES = [tile(0.47, 0.46), tile(0.5, 0.5), tile(0.54, 0.55)]


def test_patches_over_a_shaded_ball_mark_all_of_it():
    frame, inside = shaded_ball()
    result = ColorCalibrator().add_patches(frame, TILES)
    marked = result.mask > 0
    assert (marked & inside).sum() / inside.sum() > 0.9
    assert (marked & ~inside).sum() < 0.05 * inside.sum()
    assert result.detection.found and result.other_regions == 0
    assert result.ignored_patches == 0
    assert result.sample_count > 100  # many pixels, not one per tile


def test_a_single_click_marks_less_of_a_shaded_ball():
    frame, inside = shaded_ball()
    by_click = ColorCalibrator().add_clicks(frame, [BALL])
    by_patches = ColorCalibrator().add_patches(frame, TILES)
    assert (by_patches.mask > 0).sum() >= (by_click.mask > 0).sum()


def test_a_background_patch_adds_nothing_and_is_reported():
    frame, _ = shaded_ball()
    calibrator = ColorCalibrator()
    result = calibrator.add_patches(frame, [TILES[1], tile(0.1, 0.1)])
    assert result.ignored_patches == 1
    plain = ColorCalibrator().add_patches(frame, [TILES[1]])
    assert result.settings == plain.settings
    with pytest.raises(UnusableColorError):
        ColorCalibrator().add_patches(frame, [tile(0.1, 0.1)])


def test_patches_must_lie_in_the_frame():
    frame, _ = shaded_ball()
    with pytest.raises(ValueError):
        ColorCalibrator().add_patches(frame, [(0.5, 0.5, 1.2, 0.6)])
    with pytest.raises(ValueError):
        ColorCalibrator().add_patches(frame, [])


NEAR = ((21, 200, 200), (0.2, 0.25), 0.07)  # hue just inside the range
SAME = ((15, 200, 200), (0.2, 0.25), 0.07)


def test_excluding_a_region_of_another_hue_leaves_the_ball_alone():
    frame, inside = shaded_ball(extras=[NEAR])
    calibrator = ColorCalibrator()
    before = calibrator.add_patches(frame, TILES)
    assert before.other_regions == 1
    after = calibrator.add_exclusions(frame, [(0.2, 0.25)])
    assert after.other_regions == 0 and after.not_separable == ()
    assert after.settings.hue_half_width < before.settings.hue_half_width
    assert (after.mask > 0)[inside].mean() > 0.8  # the ball is still marked


def test_a_region_of_the_same_color_is_not_separable():
    frame, _ = shaded_ball(extras=[SAME])
    calibrator = ColorCalibrator()
    before = calibrator.add_patches(frame, TILES)
    after = calibrator.add_exclusions(frame, [(0.2, 0.25)])
    assert after.not_separable == ((0.2, 0.25),)
    assert after.settings == before.settings
    assert after.other_regions == 1


def test_the_result_does_not_depend_on_the_order():
    frame, _ = shaded_ball(extras=[NEAR])
    first = ColorCalibrator()
    first.add_patches(frame, [TILES[0]])
    first.add_exclusions(frame, [(0.2, 0.25)])
    one = first.add_patches(frame, TILES[1:])
    second = ColorCalibrator()
    second.add_patches(frame, TILES[1:])
    two_step = second.add_patches(frame, [TILES[0]])
    two = second.add_exclusions(frame, [(0.2, 0.25)])
    assert one.settings == two.settings
    assert two_step.settings != two.settings or two.other_regions == 0


def test_more_picks_after_an_exclusion_do_not_bring_the_region_back():
    frame, _ = shaded_ball(extras=[NEAR])
    calibrator = ColorCalibrator()
    calibrator.add_patches(frame, TILES[:2])
    calibrator.add_exclusions(frame, [(0.2, 0.25)])
    for rect in (TILES[2], tile(0.5, 0.45)):
        result = calibrator.add_patches(frame, [rect])
        assert result.other_regions == 0 and result.not_separable == ()
    result = calibrator.add_clicks(frame, [BALL])
    assert result.other_regions == 0


def test_regions_say_which_hold_the_wand():
    frame, _ = shaded_ball(extras=[NEAR])
    result = ColorCalibrator().add_patches(frame, TILES)
    wand = [r for r in result.regions if r.wand]
    other = [r for r in result.regions if not r.wand]
    assert len(wand) == 1 and len(other) == 1
    assert wand[0].horizontal == pytest.approx(0.5, abs=0.03)
    assert other[0].horizontal == pytest.approx(0.2, abs=0.03)
    assert other[0].area > 0


def test_a_calibrator_without_exclusions_is_unchanged():
    frame, _ = shaded_ball()
    plain = ColorCalibrator()
    result = plain.add_clicks(frame, [BALL])
    assert result.not_separable == () and result.ignored_patches == 0
    assert result.settings != VisionSettings()


def test_the_result_carries_the_region_of_every_pixel():
    frame, inside = shaded_ball(extras=[NEAR])
    result = ColorCalibrator().add_patches(frame, TILES)
    assert result.labels.shape == frame.shape[:2]
    wand = next(r for r in result.regions if r.wand)
    assert (result.labels[inside] == wand.label).mean() > 0.9
    other = next(r for r in result.regions if not r.wand)
    assert result.labels[int(0.25 * H), int(0.2 * W)] == other.label
