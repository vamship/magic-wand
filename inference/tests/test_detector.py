import numpy as np
import pytest
from support import rest, scene_frames

from wand_core.settings import MotionSettings, VisionSettings
from wand_core.testing.synthetic import (
    SceneStyle,
    circle_path,
    line_path,
)
from wand_core.types import DiscardReason, SegmenterState
from wand_infer.detector import Detector

SIZE = (640, 480)


def run(detector, centers, **kwargs):
    outputs = [
        detector.process(image, timestamp)
        for image, timestamp in scene_frames(centers, **kwargs)
    ]
    return outputs


def resting_gesture_centers(extra=None):
    start = (0.3, 0.5)
    path = [tuple(p) for p in line_path(30, start, (0.7, 0.5))]
    return rest(start, 15) + path + rest(path[-1], 20)


def test_a_moving_disc_gives_one_gesture_along_its_path():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE)
    outputs = run(detector, resting_gesture_centers())
    gestures = [o.gesture for o in outputs if o.gesture is not None]
    assert len(gestures) == 1
    positions = gestures[0].positions
    assert positions[0].horizontal == pytest.approx(0.3, abs=0.05)
    assert positions[-1].horizontal == pytest.approx(0.7, abs=0.05)
    assert all(abs(p.vertical - 0.5) < 0.02 for p in positions)
    assert not any(o.discard for o in outputs)


def test_the_readings_change_from_idle_to_moving_and_back():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE)
    outputs = run(detector, resting_gesture_centers())
    moving = [o.reading.moving for o in outputs]
    assert not moving[5]
    assert any(moving[15:45])
    assert not moving[-1]
    reading = outputs[20].reading
    assert reading.found and reading.horizontal is not None
    assert reading.start_speed == MotionSettings().start_speed
    assert reading.end_speed == MotionSettings().end_speed
    assert outputs[-1].reading.state is SegmenterState.IDLE


def reasons(outputs):
    return [o.discard.reason for o in outputs if o.discard]


def test_a_quick_flick_is_too_short():
    start = (0.3, 0.5)
    flick = [tuple(p) for p in line_path(5, start, (0.7, 0.5))]
    centers = rest(start, 10) + flick + rest(flick[-1], 20)
    outputs = run(Detector(VisionSettings(), MotionSettings(), SIZE), centers)
    assert reasons(outputs) == [DiscardReason.TOO_SHORT]
    assert not any(o.gesture for o in outputs)


def test_a_tiny_quick_wiggle_is_too_small():
    wiggle = [(0.5 + (0.02 if i % 2 else -0.02), 0.5) for i in range(20)]
    centers = rest((0.5, 0.5), 10) + wiggle + rest((0.5, 0.5), 20)
    outputs = run(Detector(VisionSettings(), MotionSettings(), SIZE), centers)
    assert reasons(outputs) == [DiscardReason.TOO_SMALL]


def test_endless_motion_is_too_long():
    loops = [tuple(p) for p in circle_path(150, turns=6, radius=0.25)]
    centers = rest(loops[0], 10) + loops
    outputs = run(Detector(VisionSettings(), MotionSettings(), SIZE), centers)
    assert DiscardReason.TOO_LONG in reasons(outputs)


def test_losing_the_wand_during_motion_is_tracking_lost():
    start = (0.3, 0.5)
    path = [tuple(p) for p in line_path(10, start, (0.5, 0.5))]
    centers = rest(start, 10) + path + [None] * 15
    outputs = run(Detector(VisionSettings(), MotionSettings(), SIZE), centers)
    assert reasons(outputs) == [DiscardReason.TRACKING_LOST]


def test_track_mode_finds_the_tip_but_reports_no_gesture():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE, detect=False)
    outputs = run(detector, resting_gesture_centers())
    assert not any(o.gesture or o.discard for o in outputs)
    assert all(o.detection.found for o in outputs)
    assert any(o.reading.moving for o in outputs)


def test_switching_detect_on_restores_gestures():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE, detect=False)
    assert not detector.detect
    run(detector, resting_gesture_centers())
    detector.set_detect(True)
    assert detector.detect
    outputs = run(detector, resting_gesture_centers(), start_s=10.0)
    assert sum(o.gesture is not None for o in outputs) == 1


def test_replacing_the_vision_settings_changes_what_is_found():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE)
    green = SceneStyle(disk_hsv=(60, 220, 230))
    frames = scene_frames([(0.5, 0.5)] * 3, style=green)
    assert not detector.process(*frames[0]).detection.found
    detector.apply_vision(VisionSettings(hue_center=60, hue_half_width=8))
    assert detector.vision.hue_center == 60
    assert detector.process(*frames[1]).detection.found


def test_replacing_the_motion_settings():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE)
    detector.apply_motion(MotionSettings(start_speed=0.5, end_speed=0.2))
    assert detector.motion.start_speed == 0.5
    frames = scene_frames([(0.5, 0.5)] * 2)
    assert detector.process(*frames[0]).reading.start_speed == 0.5


def test_the_mask_has_the_frame_size():
    detector = Detector(VisionSettings(), MotionSettings(), SIZE)
    assert detector.mask is None
    image, timestamp = scene_frames([(0.5, 0.5)])[0]
    detector.process(image, timestamp)
    assert detector.mask.shape == (480, 640)
    assert np.count_nonzero(detector.mask) > 0
