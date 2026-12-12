import shutil
from pathlib import Path

import numpy as np
import pytest
from support import scene_frames
from test_capture_engine import QueueSource, gesture_centers, wait_until

from wand_core.classifiers import Prediction
from wand_core.settings import WorkingSettings, save_profile
from wand_infer.catalog import Catalog
from wand_infer.recognizer import Outcome
from wand_infer.run import BeginError, JourneyError, RunService
from wand_infer.settings import load_inference_settings
from wand_infer.state import ApplicationState, Stage

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config"


@pytest.fixture
def config(tmp_path):
    folder = tmp_path / "config"
    shutil.copytree(
        REPO_CONFIG, folder, ignore=shutil.ignore_patterns("*.local.yaml")
    )
    return folder


@pytest.fixture
def make(config, tmp_path):
    services = []

    def build(source=None, settings=None):
        state = ApplicationState()
        source = source or QueueSource()
        settings = settings or load_inference_settings(config)
        catalog = Catalog(config, tmp_path / "models", lambda: [])
        actions = []
        service = RunService(
            state,
            config,
            settings,
            catalog,
            on_action=actions.append,
            source_factory=lambda index, mode: source,
        )
        services.append(service)
        return service, state, source, actions

    yield build
    for service in services:
        service.shutdown()


def prediction(label, confidence):
    return Prediction(label, confidence, np.array([confidence, 1 - confidence]))


def outcome(label, confidence):
    return Outcome(None, prediction=prediction(label, confidence), time_ms=1.0)


def test_begin_prepares_everything_and_enters_the_wand_shop(make):
    service, state, source, _ = make()
    service.begin()
    snapshot = state.snapshot
    assert source.opened and snapshot.journey.active
    assert snapshot.journey.stage is Stage.WAND_SHOP
    assert snapshot.journey.reached == (Stage.GATE, Stage.WAND_SHOP)
    assert snapshot.model.mock and snapshot.model.labels
    assert snapshot.selection.model == snapshot.model.id
    assert snapshot.camera.actual is not None


def test_begin_twice_is_refused(make):
    service, *_ = make()
    service.begin()
    with pytest.raises(JourneyError):
        service.begin()


def test_a_camera_that_cannot_open_fails_and_releases_everything(make):
    service, state, *_ = make(QueueSource(fail_open=True))
    with pytest.raises(BeginError, match="cannot open camera"):
        service.begin()
    journey = state.snapshot.journey
    assert not journey.active and "cannot open" in journey.failure
    assert service.engine is None and service.recognizer is None


def test_an_unusable_model_fails(make):
    service, state, *_ = make()
    with pytest.raises(BeginError, match="no-such-model"):
        service.begin(model="no-such-model")
    assert state.snapshot.journey.failure


def test_end_returns_to_the_gate_and_keeps_the_camera_open(make):
    service, state, source, _ = make()
    service.begin()
    service.end()
    assert not source.closed and service.engine.running
    assert state.snapshot.journey.stage is Stage.GATE
    assert not state.snapshot.journey.active
    assert service.recognizer is None and service.induction is None
    service.begin()  # and can begin again, on the same camera
    assert state.snapshot.journey.active
    service.shutdown()
    assert source.closed and service.engine is None


def test_the_camera_is_open_at_the_gate_and_the_journey_uses_it(make):
    service, state, source, _ = make()
    service.show_camera(0)
    assert source.opened and service.engine.running
    engine = service.engine
    service.show_camera(0)  # the same camera: nothing changes
    assert service.engine is engine
    service.begin(0)
    assert service.engine is engine and state.snapshot.journey.active
    service.go_to(Stage.GATE)  # back at the Gate the camera is still open
    assert service.engine.running and not source.closed


def test_choosing_another_camera_ends_the_journey_and_opens_it(make):
    sources = {}
    service, state, source, _ = make()
    service._source_factory = lambda i, m: sources.setdefault(i, QueueSource())
    service.begin(0)
    service.show_camera(1)
    assert not state.snapshot.journey.active
    assert sources[0].closed and sources[1].opened
    assert service.engine.running


def test_a_camera_that_cannot_open_is_reported_and_not_kept(make):
    service, state, source, _ = make(QueueSource(fail_open=True))
    with pytest.raises(BeginError, match="cannot open"):
        service.show_camera(0)
    assert service.engine is None


def test_the_journey_cannot_skip_what_is_not_done(make):
    service, state, *_ = make()
    service.begin()
    with pytest.raises(JourneyError, match="choose a wand"):
        service.advance()
    service.induction.choose_wand(service.induction.wands()[0].id)
    assert service.advance() is Stage.ATTUNEMENT
    with pytest.raises(JourneyError, match="attunement"):
        service.advance()
    with pytest.raises(JourneyError, match="not been reached"):
        service.go_to(Stage.PRACTICE_HALL)
    service.go_to(Stage.WAND_SHOP)
    assert state.snapshot.journey.stage is Stage.WAND_SHOP
    assert Stage.ATTUNEMENT in state.snapshot.journey.reached


def test_a_profile_enters_the_practice_hall(make, config):
    save_profile(config, "mine", WorkingSettings())
    service, state, *_ = make()
    service.begin(profile="mine")
    assert state.snapshot.journey.stage is Stage.PRACTICE_HALL
    assert Stage.TRAINING_GROUND in state.snapshot.journey.reached
    assert state.snapshot.settings.profile == "mine"


def test_the_engine_detects_only_where_gestures_are_wanted(make, config):
    save_profile(config, "mine", WorkingSettings())
    service, state, *_ = make()
    service.begin(profile="mine")
    assert service.engine._detect is True
    service.go_to(Stage.ATTUNEMENT)
    assert service.engine._detect is False
    service.go_to(Stage.PRACTICE_HALL)
    service.advance()
    assert state.snapshot.journey.stage is Stage.SPELL_CHAMBER
    service.pause()
    assert service.engine._detect is False and state.snapshot.journey.paused
    service.resume()
    assert service.engine._detect is True


def test_pause_is_for_the_chamber_only(make, config):
    save_profile(config, "mine", WorkingSettings())
    service, *_ = make()
    service.begin(profile="mine")
    with pytest.raises(JourneyError, match="chamber"):
        service.pause()


def test_predictions_are_routed_by_stage(make, config):
    save_profile(config, "mine", WorkingSettings())
    service, state, _, actions = make()
    service.begin(profile="mine")
    label = state.snapshot.model.labels[0].id
    service.induction.choose_practice(label)
    service._route(outcome(label, 0.99))
    assert state.snapshot.practice.attempt.spell == label
    assert actions == [] and state.snapshot.history == ()  # no effects
    service.advance()
    service._route(outcome(label, 0.99))
    assert len(actions) == 1 and state.snapshot.latest_result.label == label
    service.pause()
    service._route(outcome(label, 0.99))
    assert len(actions) == 1  # paused: dropped
    service.resume()
    service._route(outcome(label, 0.01))
    assert state.snapshot.ignored_count == 1
    service.go_to(Stage.ATTUNEMENT)
    service._route(outcome(label, 0.99))
    assert len(actions) == 1 and state.snapshot.ignored_count == 1


def test_a_strictness_survives_the_end_of_a_journey(make):
    service, state, *_ = make()
    service.begin()
    service.set_strictness(0.9)
    service.end()
    service.begin()
    assert state.snapshot.strictness == 0.9


def test_a_gesture_in_the_chamber_gets_a_result_or_is_ignored(make, config):
    save_profile(config, "mine", WorkingSettings())
    service, state, source, _ = make()
    service.begin(profile="mine")
    service.advance()
    source.feed(scene_frames(gesture_centers()))
    wait_until(
        lambda: state.snapshot.ignored_count + len(state.snapshot.history) == 1
    )
