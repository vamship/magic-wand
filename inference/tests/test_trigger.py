import numpy as np
import pytest

from wand_core.classifiers import Prediction
from wand_infer.settings import ActionsSettings
from wand_infer.state import ApplicationState
from wand_infer.trigger import (
    ActionTrigger,
    UnknownSpellError,
    confidence_position,
)

NAMES = {"alohomora": "Alohomora", "reparo": "Reparo", "silencio": "Silencio"}


def make_actions(strictness=0.5):
    return ActionsSettings.model_validate(
        {
            "strictness": strictness,
            "threshold_range": {"min": 0.4, "max": 0.9},
            "default": {
                "effect": "sparkle",
                "color": "#ffd166",
                "sound": "chime",
            },
            "spells": {
                "alohomora": {
                    "effect": "ripple",
                    "color": "#f2c14e",
                    "sound": "bell",
                },
                "reparo": {
                    "effect": "flash",
                    "color": "#7bdff2",
                    "text": "Fixed!",
                },
            },
        }
    )


def prediction(label="alohomora", confidence=0.9):
    return Prediction(label, confidence, np.array([confidence, 1 - confidence]))


@pytest.fixture
def setup():
    state = ApplicationState()
    events = []
    trigger = ActionTrigger(
        state,
        make_actions(),
        NAMES,
        history_size=3,
        on_action=events.append,
        clock=lambda: 100.0,
    )
    return state, trigger, events


def test_the_state_starts_with_the_strictness_and_threshold(setup):
    state, trigger, _ = setup
    assert state.snapshot.strictness == 0.5
    assert state.snapshot.threshold == pytest.approx(0.65)
    assert trigger.threshold == pytest.approx(0.65)


def test_a_confidence_equal_to_the_threshold_is_recognized(setup):
    state, trigger, events = setup
    assert trigger.handle(prediction(confidence=0.65))
    assert len(events) == 1
    assert state.snapshot.latest_result.confidence == 0.65


def test_a_confidence_just_below_is_ignored_and_counted(setup):
    state, trigger, events = setup
    assert not trigger.handle(prediction(confidence=0.6499))
    assert events == []
    assert state.snapshot.history == ()
    assert state.snapshot.latest_result is None
    assert state.snapshot.ignored_count == 1
    trigger.handle(prediction(confidence=0.1))
    assert state.snapshot.ignored_count == 2


def test_strictness_maps_across_the_range(setup):
    state, trigger, _ = setup
    trigger.set_strictness(0)
    assert state.snapshot.threshold == pytest.approx(0.4)
    trigger.set_strictness(1)
    assert state.snapshot.threshold == pytest.approx(0.9)
    assert state.snapshot.strictness == 1
    for bad in (-0.1, 1.1):
        with pytest.raises(ValueError):
            trigger.set_strictness(bad)
    assert trigger.strictness == 1


def test_a_changed_strictness_applies_to_the_next_prediction(setup):
    state, trigger, events = setup
    assert trigger.handle(prediction(confidence=0.7))
    trigger.set_strictness(1.0)
    assert not trigger.handle(prediction(confidence=0.7))
    assert len(state.snapshot.history) == 1  # earlier results stay
    assert state.snapshot.history[0].confidence == 0.7


def test_the_position_is_zero_at_the_threshold_and_one_at_one():
    assert confidence_position(0.65, 0.65) == 0.0
    assert confidence_position(1.0, 0.65) == 1.0
    assert confidence_position(0.825, 0.65) == pytest.approx(0.5)
    assert confidence_position(0.5, 0.65) == 0.0
    assert confidence_position(0.99, 1.0) == 1.0


def test_a_recognized_result_carries_what_the_page_shows(setup):
    state, trigger, events = setup
    trigger.handle(prediction(confidence=0.825), time_ms=1.5)
    result = state.snapshot.latest_result
    assert (result.id, result.label, result.name) == (
        1,
        "alohomora",
        "Alohomora",
    )
    assert result.position == pytest.approx(0.5)
    assert result.time_ms == 1.5 and result.time_s == 100.0


def test_the_action_comes_from_the_entry_or_the_default(setup):
    _, trigger, events = setup
    trigger.handle(prediction("alohomora"))
    trigger.handle(prediction("reparo"))
    trigger.handle(prediction("silencio"))
    first, second, third = events
    assert (first.effect, first.color, first.sound) == (
        "ripple",
        "#f2c14e",
        "bell",
    )
    assert first.text == "Alohomora"  # the display name
    assert second.text == "Fixed!" and second.sound is None
    assert (third.effect, third.sound) == ("sparkle", "chime")
    assert third.kind == "recognized"
    assert [e.id for e in events] == [1, 2, 3]


def test_the_history_keeps_the_newest_results_first(setup):
    state, trigger, _ = setup
    for index in range(5):
        trigger.handle(prediction(confidence=0.7 + index * 0.01))
    history = state.snapshot.history
    assert [h.id for h in history] == [5, 4, 3]
    assert state.snapshot.latest_result.id == 5


def test_a_preview_sends_an_event_and_no_result(setup):
    state, trigger, events = setup
    event = trigger.preview("reparo")
    assert events == [event]
    assert event.kind == "preview" and event.confidence == 1.0
    assert event.effect == "flash" and event.id == 0
    assert state.snapshot.history == ()
    assert state.snapshot.latest_result is None
    with pytest.raises(UnknownSpellError):
        trigger.preview("nothing")


def test_an_unnamed_label_is_shown_by_its_id():
    state = ApplicationState()
    events = []
    trigger = ActionTrigger(
        state, make_actions(), {}, 3, on_action=events.append
    )
    trigger.handle(prediction("mystery", 0.9))
    assert state.snapshot.latest_result.name == "mystery"
    assert events[0].text == "mystery"
