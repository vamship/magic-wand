import math

import numpy as np
import pytest

from wand_core.calibration.motion import calibrate_motion
from wand_core.settings import MotionSettings
from wand_core.types import TipDetection
from wand_infer.induction.training import (
    SETTLE_S,
    STILL_S,
    WAVE_S,
    TrainingGround,
)
from wand_infer.state import ApplicationState, TrainingStep

ASPECT = 4 / 3
FPS = 30.0


class Rig:
    """A bonding and a simulated hand."""

    def __init__(self):
        self.state = ApplicationState()
        self.applied = []
        self.ground = TrainingGround(
            self.state, MotionSettings(), ASPECT, self.applied.append
        )
        self.t = 0.0
        self.detections = []
        self.rng = np.random.default_rng(0)

    @property
    def view(self):
        return self.state.snapshot.training

    def frame(self, position=(0.5, 0.5), found=True, noise=0.0005):
        if found:
            x, y = position + self.rng.normal(0, noise, 2)
            detection = TipDetection(self.t, True, float(x), float(y), 0.04)
        else:
            detection = TipDetection(self.t, False)
        self.detections.append(detection)
        extra = self.ground.on_frame(detection)
        self.t += 1 / FPS
        return extra

    def hold(self, seconds, **kwargs):
        for _ in range(round(seconds * FPS)):
            self.frame(**kwargs)

    def wave(self, seconds, hertz=1.5, amplitude=0.25):
        """Any movement at all: here a sweep across, but it need not be."""
        for _ in range(round(seconds * FPS)):
            phase = 2 * math.pi * hertz * self.t
            self.frame(position=(0.5 + amplitude * math.sin(phase), 0.5))


def finish_still(rig):
    rig.ground.start()
    rig.hold(SETTLE_S + STILL_S + 0.2)
    assert rig.view.step is TrainingStep.WAVE


def test_nothing_happens_before_it_is_started():
    rig = Rig()
    assert rig.frame() is None
    assert rig.view.step is TrainingStep.IDLE


def test_stillness_is_held_for_a_few_seconds_and_then_the_waving_begins():
    rig = Rig()
    rig.ground.start()
    assert rig.view.step is TrainingStep.STILL
    assert "still" in rig.view.message.lower()
    rig.hold((SETTLE_S + STILL_S) / 2)
    assert 0.2 < rig.view.progress < 0.7 and rig.view.on_target
    rig.hold((SETTLE_S + STILL_S) / 2 + 0.2)
    assert rig.view.step is TrainingStep.WAVE
    assert rig.view.progress < 0.2
    assert "any way" in rig.view.message.lower()


def test_any_movement_completes_the_bonding():
    rig = Rig()
    finish_still(rig)
    rig.wave(SETTLE_S + WAVE_S + 0.3)
    view = rig.view
    assert view.step is TrainingStep.DONE and view.failed is None
    assert view.progress == 1.0
    assert 0.0 <= view.steadiness <= 1.0 and 0.0 <= view.swiftness <= 1.0
    assert len(rig.applied) == 1
    settings = rig.applied[0]
    assert settings.end_speed < settings.start_speed
    assert settings != MotionSettings()


@pytest.mark.parametrize("hertz", [1.0, 2.5])
def test_slower_and_quicker_movement_both_work(hertz):
    rig = Rig()
    finish_still(rig)
    rig.wave(SETTLE_S + WAVE_S + 0.3, hertz=hertz)
    assert rig.view.step is TrainingStep.DONE


def test_the_settings_equal_the_calibrators_on_the_same_detections():
    rig = Rig()
    finish_still(rig)
    rig.wave(SETTLE_S + WAVE_S + 0.3)
    start = SETTLE_S
    still = [
        d for d in rig.detections if start <= d.timestamp_s < start + STILL_S
    ]
    waved = [d for d in rig.detections if d.timestamp_s >= STILL_S + 2 * start]
    result = calibrate_motion(still, waved, MotionSettings(), ASPECT)
    assert result.settings.end_speed == pytest.approx(
        rig.applied[0].end_speed, rel=0.5
    )


def test_holding_still_instead_of_moving_says_so_and_can_be_repeated():
    rig = Rig()
    finish_still(rig)
    rig.hold(SETTLE_S + WAVE_S + 0.3)
    view = rig.view
    assert view.step is TrainingStep.WAVE and view.failed == "not_calibrated"
    assert "faster" in view.message or "wave" in view.message.lower()
    assert rig.applied == []
    rig.ground.start()  # repeat the waving, not the stillness
    assert view.failed is None or rig.view.failed is None
    assert rig.view.step is TrainingStep.WAVE and rig.view.progress == 0.0
    rig.wave(SETTLE_S + WAVE_S + 0.3)
    assert rig.view.step is TrainingStep.DONE


def test_no_tip_for_two_seconds_gives_the_not_found_message():
    rig = Rig()
    rig.ground.start()
    rig.hold(0.3)
    rig.hold(2.3, found=False)
    assert rig.view.failed == "not_found"
    assert "cannot see" in rig.view.message
    rig.ground.start()
    rig.hold(1.0)
    assert rig.view.failed is None


def test_training_again_after_it_is_done_starts_from_the_stillness():
    rig = Rig()
    finish_still(rig)
    rig.wave(SETTLE_S + WAVE_S + 0.3)
    assert rig.view.step is TrainingStep.DONE
    rig.ground.start()
    assert rig.view.step is TrainingStep.STILL
    assert rig.view.progress == 0.0 and rig.view.failed is None


def test_reset_forgets_everything():
    rig = Rig()
    finish_still(rig)
    rig.ground.reset()
    assert rig.view.step is TrainingStep.IDLE and rig.view.progress == 0.0
