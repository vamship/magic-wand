"""The Action Trigger: predictions become recognized spells and actions.

A prediction at or above the threshold is a recognized spell; one below it
is ignored and only counted (``inference/docs/design.md`` section 4.9). The
threshold follows from the strictness.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from wand_core.classifiers import Prediction
from wand_infer.settings import ActionsSettings
from wand_infer.state import (
    ApplicationState,
    Owner,
    RecognizedSpell,
)

RECOGNIZED = "recognized"
PREVIEW = "preview"


class UnknownSpellError(KeyError):
    """A preview was asked for a spell the model does not have."""


@dataclass(frozen=True)
class ActionEvent:
    """What the Web UI must perform: the ``action`` event."""

    id: int
    kind: str
    label: str
    name: str
    confidence: float
    position: float
    effect: str
    color: str
    text: str
    sound: str | None


def confidence_position(confidence: float, threshold: float) -> float:
    """Where the confidence lies between the threshold (0) and 1 (1)."""
    if threshold >= 1.0:
        return 1.0
    return min(max((confidence - threshold) / (1.0 - threshold), 0.0), 1.0)


class ActionTrigger:
    def __init__(
        self,
        state: ApplicationState,
        actions: ActionsSettings,
        names: Mapping[str, str],
        history_size: int,
        on_action: Callable[[ActionEvent], None] | None = None,
        strictness: float | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._state = state
        self._actions = actions
        self._names = dict(names)
        self._history_size = history_size
        self._on_action = on_action or (lambda event: None)
        self._clock = clock
        self._lock = threading.Lock()
        self._next_id = 1
        self._strictness = (
            actions.strictness if strictness is None else strictness
        )
        state.update(
            Owner.ACTION_TRIGGER,
            strictness=self._strictness,
            threshold=actions.threshold_for(self._strictness),
            latest_result=None,
            history=(),
            ignored_count=0,
        )

    # --- Strictness ----------------------------------------------------------

    @property
    def strictness(self) -> float:
        return self._strictness

    @property
    def threshold(self) -> float:
        return self._actions.threshold_for(self._strictness)

    def set_strictness(self, strictness: float) -> None:
        """Change the strictness; it applies to the next prediction."""
        threshold = self._actions.threshold_for(strictness)  # checks 0 to 1
        with self._lock:
            self._strictness = strictness
        self._state.update(
            Owner.ACTION_TRIGGER, strictness=strictness, threshold=threshold
        )

    # --- Predictions ---------------------------------------------------------

    def handle(self, prediction: Prediction, time_ms: float = 0.0) -> bool:
        """Recognize or ignore a prediction. Returns true if recognized."""
        with self._lock:
            threshold = self.threshold
            if prediction.confidence < threshold:
                recognized = None
            else:
                recognized = RecognizedSpell(
                    id=self._next_id,
                    time_s=self._clock(),
                    label=prediction.label,
                    name=self._name(prediction.label),
                    confidence=prediction.confidence,
                    position=confidence_position(
                        prediction.confidence, threshold
                    ),
                    time_ms=time_ms,
                )
                self._next_id += 1
        if recognized is None:
            self._state.modify(
                Owner.ACTION_TRIGGER,
                lambda s: {"ignored_count": s.ignored_count + 1},
            )
            return False
        keep = self._history_size
        self._state.modify(
            Owner.ACTION_TRIGGER,
            lambda s: {
                "latest_result": recognized,
                "history": (recognized, *s.history)[:keep],
            },
        )
        self._on_action(self._event(recognized, RECOGNIZED))
        return True

    def preview(self, label: str) -> ActionEvent:
        """Send the action of a spell with no gesture (design 4.9)."""
        if label not in self._names:
            raise UnknownSpellError(label)
        spell = RecognizedSpell(
            0, self._clock(), label, self._name(label), 1.0, 1.0, 0.0
        )
        event = self._event(spell, PREVIEW)
        self._on_action(event)
        return event

    # --- Helpers -------------------------------------------------------------

    def _name(self, label: str) -> str:
        return self._names.get(label, label)

    def _event(self, spell: RecognizedSpell, kind: str) -> ActionEvent:
        action = self._actions.action_for(spell.label)
        return ActionEvent(
            id=spell.id,
            kind=kind,
            label=spell.label,
            name=spell.name,
            confidence=spell.confidence,
            position=spell.position,
            effect=action.effect,
            color=action.color,
            text=action.text or spell.name,
            sound=action.sound,
        )
