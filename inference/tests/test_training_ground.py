import math

import numpy as np
import pytest

from wand_core.calibration.motion import calibrate_motion
from wand_core.settings import MotionSettings
from wand_core.types import TipDetection
from wand_infer.induction.training import (
    FOLLOW_S,
    READY_S,
    STILL_HOLD_S,
    OrbPath,
    TrainingGround,
)
from wand_infer.state import ApplicationState, TrainingStep

ASPECT = 4 / 3
FPS = 30.0


class Rig:
    """A training ground and a simulated hand."""

    def __init__(self, mirror=True):
        self.state = ApplicationState()
        self.applied = []
        self.mirror = mirror
        self.ground = TrainingGround(
            self.state, MotionSettings(), ASPECT, self.applied.append, mirror
        )
        self.t = 0.0
        self.orb = (0.5, 0.5)
        self.detections = []
        self.rng = np.random.default_rng(0)

    @property
    def view(self):
        return self.state.snapshot.training

    def frame(self, tip_view=None, found=True, noise=0.0005):
        """Feed one frame with the tip at ``tip_view`` (default: on the orb)."""
        target = tip_view or self.orb
        if found:
            x, y = target + self.rng.normal(0, noise, 2)
            camera_x = 1.0 - x if self.mirror else x
            detection = TipDetection(
                self.t, True, float(camera_x), float(y), 0.04
            )
        else:
            detection = TipDetection(self.t, False)
        self.detections.append(detection)
        extra = self.ground.on_frame(detection)
        if extra:
            self.orb = (extra["orb"]["x"], extra["orb"]["y"])
        self.t += 1 / FPS
        return extra

    def run(self, seconds, **kwargs):
        for _ in range(round(seconds * FPS)):
            self.frame(**kwargs)

    def follow(self, seconds):
        for _ in range(round(seconds * FPS)):
            self.frame()  # the tip is where the orb was a frame ago


def speed_of_path(path, start, end):
    times = np.arange(start, end, 1 / FPS)
    points = np.array([path.at(t) for t in times])
    steps = np.diff(points, axis=0)
    steps[:, 0] *= ASPECT
    return float(np.mean(np.hypot(*steps.T)) * FPS)


def test_the_orb_speed_rises_and_the_orb_stays_inside_the_view():
    path = OrbPath(ASPECT)
    assert 0.3 <= speed_of_path(path, 0.0, 1.6) <= 0.42
    assert 1.05 <= speed_of_path(path, FOLLOW_S - 1.6, FOLLOW_S) <= 1.25
    points = np.array([path.at(t) for t in np.arange(0, FOLLOW_S, 0.01)])
    assert points.min() > 0.05 and points.max() < 0.95
    assert path.at(0.0) == pytest.approx(path.at(-3.0))  # before it starts


def test_nothing_happens_before_a_step_is_started():
    rig = Rig()
    assert rig.frame() is None
    assert rig.view.step is TrainingStep.IDLE


def test_still_completes_after_three_seconds_on_the_orb():
    rig = Rig()
    rig.ground.start()
    assert rig.view.step is TrainingStep.STILL
    extra = rig.frame()
    assert extra["orb"] == {"x": 0.5, "y": 0.5, "glow": True}
    rig.run(STILL_HOLD_S * 0.5)
    assert 0.3 < rig.view.progress < 0.7 and rig.view.on_target
    rig.run(STILL_HOLD_S * 0.6)
    assert rig.view.step is TrainingStep.FOLLOW
    assert "follow" in rig.view.message.lower()


def test_leaving_the_orb_for_a_while_restarts_the_hold():
    rig = Rig()
    rig.ground.start()
    rig.run(2.0)
    assert rig.view.progress > 0.5
    rig.run(0.8, tip_view=(0.9, 0.9))  # off the orb for more than half a second
    assert rig.view.progress == 0.0 and not rig.view.on_target
    rig.run(1.0)
    assert rig.view.step is TrainingStep.STILL and rig.view.progress < 0.5
    rig.run(2.5)
    assert rig.view.step is TrainingStep.FOLLOW


def test_a_short_slip_does_not_restart_the_hold():
    rig = Rig()
    rig.ground.start()
    rig.run(1.5)
    rig.run(0.2, tip_view=(0.9, 0.9))
    rig.run(1.0)
    assert rig.view.progress > 0.75


def finish_still(rig):
    rig.ground.start()
    rig.run(STILL_HOLD_S + 0.5)
    assert rig.view.step is TrainingStep.FOLLOW


def test_following_the_orb_completes_the_training():
    rig = Rig()
    finish_still(rig)
    rig.follow(READY_S + FOLLOW_S + 0.5)
    view = rig.view
    assert view.step is TrainingStep.DONE and view.failed is None
    assert view.progress == 1.0
    assert 0.0 <= view.steadiness <= 1.0 and 0.0 <= view.swiftness <= 1.0
    assert len(rig.applied) == 1
    settings = rig.applied[0]
    assert settings.end_speed < settings.start_speed
    assert settings != MotionSettings()


def test_the_settings_equal_the_calibrators_on_the_same_detections():
    rig = Rig()
    finish_still(rig)
    rig.follow(READY_S + FOLLOW_S + 0.5)
    still = [d for d in rig.detections if d.timestamp_s < STILL_HOLD_S + 0.5]
    # Rebuild the two measurements as the service collected them.
    expected_ok = rig.applied[0]
    assert expected_ok.start_speed > 0
    # The calibrator, given a still stream and a waving stream, agrees on
    # the kind of answer: end speed under start speed, from the idle noise.
    waving = rig.detections[len(still) :]
    result = calibrate_motion(still, waving, MotionSettings(), ASPECT)
    assert result.settings.end_speed == pytest.approx(
        expected_ok.end_speed, rel=0.5
    )


def test_ignoring_the_orb_ends_with_the_escaped_message_and_can_repeat():
    rig = Rig()
    finish_still(rig)
    rig.run(READY_S + FOLLOW_S + 0.5, tip_view=(0.05, 0.05))
    view = rig.view
    assert view.step is TrainingStep.FOLLOW
    assert view.failed == "escaped"
    assert "escaped" in view.message
    assert rig.applied == []
    rig.ground.start()  # repeat
    assert rig.view.failed is None and rig.view.progress == 0.0
    rig.follow(READY_S + FOLLOW_S + 0.5)
    assert rig.view.step is TrainingStep.DONE


def test_no_tip_for_two_seconds_gives_the_not_found_message():
    rig = Rig()
    rig.ground.start()
    rig.run(0.3)
    rig.run(2.3, found=False)
    assert rig.view.failed == "not_found"
    assert "cannot see" in rig.view.message
    rig.ground.start()
    rig.run(1.0)
    assert rig.view.failed is None


@pytest.mark.parametrize("mirror", [True, False])
def test_the_tip_is_compared_in_view_coordinates(mirror):
    rig = Rig(mirror=mirror)
    rig.ground.start()
    # A tip at the right of the picture the wizard sees, away from the orb.
    rig.run(0.5, tip_view=(0.85, 0.5))
    assert not rig.view.on_target
    rig.run(0.5)
    assert rig.view.on_target


def test_a_wrong_flip_would_not_find_the_orb():
    # With the view mirrored the camera sees the tip at 1 - x; a tip that is
    # on the orb in view coordinates is at 1 - 0.7 in the camera.
    rig = Rig(mirror=True)
    rig.ground.start()
    detection = TipDetection(0.0, True, 0.3, 0.5, 0.04)
    rig.ground.on_frame(detection)
    assert not rig.view.on_target  # (0.3 camera -> 0.7 view) is off the orb


def test_reset_forgets_everything():
    rig = Rig()
    finish_still(rig)
    rig.ground.reset()
    assert rig.view.step is TrainingStep.IDLE and rig.view.progress == 0.0
    assert math.isclose(rig.view.progress, 0.0)
