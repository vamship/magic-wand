import dataclasses
import json
import threading

import pytest

from wand_core.settings import VisionSettings
from wand_core.sources import CameraMode
from wand_infer.state import (
    FIELD_OWNERS,
    ApplicationState,
    CameraState,
    JourneyState,
    Owner,
    OwnershipError,
    SettingsState,
    Stage,
    StateSnapshot,
)


def test_a_new_state_has_the_defaults():
    snapshot = ApplicationState().snapshot
    assert snapshot.journey.stage is Stage.GATE
    assert snapshot.journey.reached == (Stage.GATE,)
    assert not snapshot.journey.active
    assert snapshot.model.id is None
    assert snapshot.latest_result is None and snapshot.history == ()
    assert snapshot.ignored_count == 0
    assert snapshot.warnings == ()


def test_every_field_has_exactly_one_owner():
    names = {f.name for f in dataclasses.fields(StateSnapshot)}
    assert set(FIELD_OWNERS) == names


def test_each_owner_writes_its_fields_only():
    state = ApplicationState()
    state.update(Owner.RUN_SERVICE, warnings=["careful"])
    state.update(Owner.CAPTURE_ENGINE, fps=29.5)
    state.update(Owner.ACTION_TRIGGER, ignored_count=2)
    state.update(Owner.INDUCTION_SERVICE, wand="ember")
    snapshot = state.snapshot
    assert snapshot.warnings == ("careful",)
    assert snapshot.fps == 29.5 and snapshot.ignored_count == 2
    assert snapshot.wand == "ember"
    with pytest.raises(OwnershipError):
        state.update(Owner.CAPTURE_ENGINE, warnings=[])
    with pytest.raises(OwnershipError):
        state.update(Owner.RUN_SERVICE, wand="x")
    with pytest.raises(OwnershipError, match="unknown"):
        state.update(Owner.RUN_SERVICE, nothing=1)
    with pytest.raises(OwnershipError, match="at least one"):
        state.update(Owner.RUN_SERVICE)


def test_subscribers_get_one_snapshot_per_update_in_order():
    state = ApplicationState()
    seen = []
    cancel = state.subscribe(seen.append)
    first = state.update(Owner.CAPTURE_ENGINE, fps=1.0)
    state.update(Owner.CAPTURE_ENGINE, fps=2.0)
    state.update(Owner.CAPTURE_ENGINE, fps=2.0)  # no change, no event
    assert [s.fps for s in seen] == [1.0, 2.0]
    assert first.fps == 1.0  # an earlier snapshot never changes
    cancel()
    state.update(Owner.CAPTURE_ENGINE, fps=3.0)
    assert len(seen) == 2


def test_a_failing_listener_does_not_stop_the_others():
    state = ApplicationState()
    seen = []

    def failing(snapshot):
        raise RuntimeError("no")

    state.subscribe(failing)
    state.subscribe(seen.append)
    state.update(Owner.CAPTURE_ENGINE, fps=1.0)
    assert len(seen) == 1


def test_concurrent_updates_leave_a_consistent_state():
    state = ApplicationState()
    seen = []
    state.subscribe(seen.append)

    def count():
        for _ in range(200):
            state.modify(
                Owner.ACTION_TRIGGER,
                lambda s: {"ignored_count": s.ignored_count + 1},
            )

    threads = [threading.Thread(target=count) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert state.snapshot.ignored_count == 800
    counts = [s.ignored_count for s in seen]
    assert counts == sorted(counts) and len(counts) == 800


def test_settings_in_a_snapshot_cannot_be_changed():
    vision = VisionSettings()
    settings = SettingsState(vision=vision)
    with pytest.raises(Exception):
        settings.vision.hue_center = 99
    vision.hue_center = 30  # the caller's copy is its own
    assert settings.vision.hue_center == 15


def test_the_dictionary_form_has_camel_case_keys_and_every_field():
    state = ApplicationState()
    state.update(
        Owner.CAPTURE_ENGINE,
        camera=CameraState("index:0", 0, CameraMode(640, 480, 30), None),
    )
    state.update(
        Owner.RUN_SERVICE,
        journey=JourneyState(Stage.WAND_SHOP, (Stage.GATE, Stage.WAND_SHOP)),
    )
    data = state.snapshot.to_json_dict()
    assert set(data) == {
        "journey", "selection", "wand", "model", "settings", "attunement",
        "training", "practice", "warnings", "camera", "fps", "strictness",
        "threshold", "latestResult", "history", "ignoredCount",
    }  # fmt: skip
    assert data["journey"]["stage"] == "wand_shop"
    assert data["journey"]["reached"] == ["gate", "wand_shop"]
    assert data["camera"]["requested"] == {
        "width": 640,
        "height": 480,
        "fps": 30,
    }
    assert data["settings"]["vision"]["hueCenter"] == 15
    assert data["attunement"]["otherRegions"] == 0
    assert json.loads(state.snapshot.to_json()) == data
