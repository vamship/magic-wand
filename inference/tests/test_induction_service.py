from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from wand_core.classifiers import Prediction
from wand_core.settings import (
    MotionSettings,
    SettingsError,
    VisionSettings,
    WorkingSettings,
    load_profile,
)
from wand_core.testing.synthetic import SceneStyle, render_frame
from wand_core.types import TipDetection
from wand_infer.induction.service import (
    InductionService,
    UnknownSpellError,
    UnknownWandError,
)
from wand_infer.settings import WandsSettings
from wand_infer.state import ApplicationState, AttunementPhase

WANDS = WandsSettings.model_validate(
    {
        "wands": [
            {
                "id": "ember",
                "name": "Ember",
                "color": "#ff8800",
                "vision": {"hue_center": 15},
            },
            {
                "id": "moss",
                "name": "Moss",
                "color": "#33aa55",
                "vision": {"hue_center": 60, "hue_half_width": 8},
            },
        ]
    }
)
SPELLS = ["alohomora", "reparo"]


@pytest.fixture
def rig(tmp_path):
    state = ApplicationState()
    frame = render_frame(SceneStyle(), (0.5, 0.5))
    service = InductionService(
        state,
        tmp_path,
        WANDS,
        WorkingSettings(),
        lambda: (frame, 0.0),
        4 / 3,
        SPELLS,
        mirror=False,
        clock=lambda: 100.0,
    )
    return state, service, tmp_path


def test_the_settings_start_as_the_defaults(rig):
    state, _, _ = rig
    settings = state.snapshot.settings
    assert settings.vision.model_dump() == VisionSettings().model_dump()
    assert settings.vision_source == "defaults"
    assert state.snapshot.wand is None


def test_choosing_a_wand_replaces_the_vision_settings_and_resets(rig):
    state, service, _ = rig
    service.choose_wand("ember")
    service.attunement.pose()
    assert state.snapshot.attunement.phase is AttunementPhase.POSE
    wand = service.choose_wand("moss")
    assert wand.id == "moss" and state.snapshot.wand == "moss"
    settings = state.snapshot.settings
    assert settings.vision.hue_center == 60
    assert settings.vision.hue_half_width == 8
    assert settings.vision_source == "wand:moss"
    assert state.snapshot.attunement.phase is AttunementPhase.IDLE
    with pytest.raises(UnknownWandError):
        service.choose_wand("nope")


def test_the_attunement_and_training_write_their_own_settings(rig):
    state, service, _ = rig
    service.choose_wand("ember")
    service.attunement.pose()
    service._set_vision(VisionSettings(hue_center=20))
    service._set_motion(MotionSettings(start_speed=0.9, end_speed=0.2))
    settings = state.snapshot.settings
    assert settings.vision.hue_center == 20
    assert settings.vision_source == "attunement"
    assert settings.motion_source == "training"
    assert settings.motion.start_speed == 0.9


def test_a_profile_round_trips_in_the_library_format(rig):
    state, service, folder = rig
    service._set_vision(VisionSettings(hue_center=33))
    service._set_motion(MotionSettings(start_speed=0.8, end_speed=0.3))
    service.save_profile("mine")
    saved = load_profile(folder, "mine")
    assert saved.vision.hue_center == 33 and saved.motion.start_speed == 0.8
    assert state.snapshot.settings.profile == "mine"
    service.choose_wand("moss")
    service.load_profile("mine")
    settings = state.snapshot.settings
    assert settings.vision.hue_center == 33
    assert settings.motion.end_speed == 0.3
    assert settings.vision_source == "profile:mine"


@pytest.mark.parametrize("name", ["../x", "a/b", "", ".hidden"])
def test_a_profile_name_with_a_path_is_refused(rig, name):
    _, service, folder = rig
    with pytest.raises(SettingsError):
        service.save_profile(name)
    assert not list(Path(folder).rglob("*.yaml"))


def test_a_missing_profile_is_an_error(rig):
    _, service, _ = rig
    with pytest.raises(SettingsError):
        service.load_profile("absent")


def test_practice_records_the_chosen_spell_and_the_favored_one(rig):
    state, service, _ = rig
    service.on_prediction(
        Prediction("reparo", 0.8, np.array([0.2, 0.8])), SPELLS
    )
    assert state.snapshot.practice.attempt is None  # nothing chosen
    service.choose_practice("alohomora")
    service.on_prediction(
        Prediction("reparo", 0.8, np.array([0.2, 0.8])), SPELLS
    )
    attempt = state.snapshot.practice.attempt
    assert attempt.spell == "alohomora"
    assert attempt.chosen_confidence == pytest.approx(0.2)
    assert (attempt.favored, attempt.favored_confidence) == ("reparo", 0.8)
    service.choose_practice(None)
    assert state.snapshot.practice.chosen is None
    assert state.snapshot.practice.attempt is None
    with pytest.raises(UnknownSpellError):
        service.choose_practice("nothing")


def test_the_frame_hook_feeds_the_stages_and_returns_the_orb(rig):
    state, service, _ = rig
    detection = TipDetection(0.0, True, 0.5, 0.5, 0.04)
    output = SimpleNamespace(detection=detection)
    assert service.on_frame(output) is None  # training not started
    service.training.start()
    extra = service.on_frame(output)
    assert extra["orb"]["glow"] is True


def test_entering_a_stage_starts_it_afresh(rig):
    state, service, _ = rig
    service.attunement.pose()
    service.enter("attunement")
    assert state.snapshot.attunement.phase is AttunementPhase.IDLE
    service.choose_practice("reparo")
    service.enter("practice_hall")
    assert state.snapshot.practice.chosen is None
