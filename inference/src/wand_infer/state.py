"""Application State: the shared record of what the application is doing.

One instance is created when the application starts and passed to every
component (never a module global). It holds one immutable snapshot. Readers
take the current snapshot with no lock; each field has one owner, the only
component allowed to write it. Every change builds a new snapshot, swaps it
in under a lock and notifies the listeners, one at a time and in order.
See ``inference/docs/design.md`` section 4.3.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import threading
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import ConfigDict

from wand_core.casing import camel_keys, to_camel
from wand_core.settings import MotionSettings, VisionSettings
from wand_core.sources import CameraMode

logger = logging.getLogger(__name__)


# --- Stages ------------------------------------------------------------------


class Stage(str, Enum):
    """The stages of the journey, in order (design section 3.1)."""

    GATE = "gate"
    WAND_SHOP = "wand_shop"
    ATTUNEMENT = "attunement"
    TRAINING_GROUND = "training_ground"
    PRACTICE_HALL = "practice_hall"
    SPELL_CHAMBER = "spell_chamber"


STAGES = tuple(Stage)


class AttunementPhase(str, Enum):
    IDLE = "idle"
    POSE = "pose"
    FIND = "find"
    TUNE = "tune"
    DONE = "done"


class TrainingStep(str, Enum):
    IDLE = "idle"
    STILL = "still"
    WAVE = "wave"
    DONE = "done"


# --- Frozen settings ---------------------------------------------------------


class FrozenVisionSettings(VisionSettings):
    """Vision settings that cannot be changed once built."""

    model_config = ConfigDict(frozen=True)


class FrozenMotionSettings(MotionSettings):
    """Motion settings that cannot be changed once built."""

    model_config = ConfigDict(frozen=True)


# --- Snapshot parts ----------------------------------------------------------


@dataclass(frozen=True)
class JourneyState:
    """Where the wizard is. ``reached`` are the stages that can be revisited.

    ``failure`` is why beginning failed, shown at the Gate. ``paused`` is
    true while casting is paused.
    """

    stage: Stage = Stage.GATE
    reached: tuple[Stage, ...] = (Stage.GATE,)
    active: bool = False
    paused: bool = False
    failure: str | None = None
    # The tuning stages to visit after the Wand Shop; None until chosen
    # (which means all of them).
    route: tuple[Stage, ...] | None = None


@dataclass(frozen=True)
class SelectionState:
    camera: int | None = None
    model: str | None = None
    profile: str | None = None


@dataclass(frozen=True)
class SpellLabel:
    id: str
    name: str


@dataclass(frozen=True)
class ModelState:
    id: str | None = None
    family: str | None = None
    mock: bool = False
    labels: tuple[SpellLabel, ...] = ()
    accuracy: float | None = None


@dataclass(frozen=True)
class SettingsState:
    """The vision and motion settings in force and where they came from."""

    vision: VisionSettings = field(default_factory=FrozenVisionSettings)
    motion: MotionSettings = field(default_factory=FrozenMotionSettings)
    vision_source: str = "defaults"
    motion_source: str = "defaults"
    profile: str | None = None

    def __post_init__(self) -> None:
        # Always hold frozen copies, so the snapshot cannot be changed by
        # whoever supplied the settings.
        object.__setattr__(
            self,
            "vision",
            FrozenVisionSettings.model_validate(self.vision.model_dump()),
        )
        object.__setattr__(
            self,
            "motion",
            FrozenMotionSettings.model_validate(self.motion.model_dump()),
        )


@dataclass(frozen=True)
class AttunementState:
    """The Attunement's phase and meter (design section 3.3).

    The two parts and the total are between 0 and 1. ``picks`` counts the
    tiles and clicks that gave the calibration a color.
    ``countdown_ends_at`` is a wall-clock time in seconds.
    """

    phase: AttunementPhase = AttunementPhase.IDLE
    countdown_ends_at: float | None = None
    picks: int = 0
    found_part: float = 0.0
    alone_part: float = 0.0
    meter: float = 0.0
    other_regions: int = 0
    guidance: str = ""
    mask_revision: int = 0


@dataclass(frozen=True)
class TrainingState:
    """The Bonding's step and its readings (design section 3.4)."""

    step: TrainingStep = TrainingStep.IDLE
    progress: float = 0.0
    on_target: bool = False
    message: str = ""
    failed: str | None = None
    steadiness: float | None = None
    swiftness: float | None = None


@dataclass(frozen=True)
class PracticeAttempt:
    """The last attempt at the chosen spell in the Practice Hall."""

    id: int
    spell: str
    chosen_confidence: float
    favored: str
    favored_confidence: float


@dataclass(frozen=True)
class PracticeState:
    chosen: str | None = None
    attempt: PracticeAttempt | None = None


@dataclass(frozen=True)
class CameraState:
    device: str | None = None
    index: int | None = None
    requested: CameraMode | None = None
    actual: CameraMode | None = None


@dataclass(frozen=True)
class RecognizedSpell:
    """One recognized gesture. ``position`` is where the confidence lies
    between the threshold (0) and 1 (1)."""

    id: int
    time_s: float
    label: str
    name: str
    confidence: float
    position: float
    time_ms: float


@dataclass(frozen=True)
class StateSnapshot:
    """Everything the application is doing at one moment. Immutable."""

    journey: JourneyState = field(default_factory=JourneyState)
    selection: SelectionState = field(default_factory=SelectionState)
    wand: str | None = None
    model: ModelState = field(default_factory=ModelState)
    settings: SettingsState = field(default_factory=SettingsState)
    attunement: AttunementState = field(default_factory=AttunementState)
    training: TrainingState = field(default_factory=TrainingState)
    practice: PracticeState = field(default_factory=PracticeState)
    warnings: tuple[str, ...] = ()
    camera: CameraState = field(default_factory=CameraState)
    fps: float | None = None
    strictness: float = 0.5
    threshold: float = 0.675
    latest_result: RecognizedSpell | None = None
    history: tuple[RecognizedSpell, ...] = ()
    ignored_count: int = 0

    def to_json_dict(self) -> dict[str, Any]:
        """The snapshot as plain data with camel case keys."""
        return {
            to_camel(f.name): _jsonable(getattr(self, f.name))
            for f in dataclasses.fields(self)
        }

    def to_json(self) -> str:
        return json.dumps(self.to_json_dict())


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (VisionSettings, MotionSettings)):
        return camel_keys(value.model_dump())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            to_camel(f.name): _jsonable(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if isinstance(value, Mapping):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


# --- Ownership ---------------------------------------------------------------


class Owner(str, Enum):
    RUN_SERVICE = "run_service"
    INDUCTION_SERVICE = "induction_service"
    CAPTURE_ENGINE = "capture_engine"
    ACTION_TRIGGER = "action_trigger"


FIELD_OWNERS: dict[str, Owner] = {
    "journey": Owner.RUN_SERVICE,
    "selection": Owner.RUN_SERVICE,
    "model": Owner.RUN_SERVICE,
    "warnings": Owner.RUN_SERVICE,
    "wand": Owner.INDUCTION_SERVICE,
    "settings": Owner.INDUCTION_SERVICE,
    "attunement": Owner.INDUCTION_SERVICE,
    "training": Owner.INDUCTION_SERVICE,
    "practice": Owner.INDUCTION_SERVICE,
    "camera": Owner.CAPTURE_ENGINE,
    "fps": Owner.CAPTURE_ENGINE,
    "strictness": Owner.ACTION_TRIGGER,
    "threshold": Owner.ACTION_TRIGGER,
    "latest_result": Owner.ACTION_TRIGGER,
    "history": Owner.ACTION_TRIGGER,
    "ignored_count": Owner.ACTION_TRIGGER,
}


class OwnershipError(PermissionError):
    """A component tried to write a field it does not own, or no field."""


Listener = Callable[[StateSnapshot], None]


class ApplicationState:
    """Holds the current snapshot and tells listeners when it changes.

    Listener callbacks run one at a time, in the order the changes were
    made, and must not block (the server's listener only enqueues).
    """

    def __init__(self) -> None:
        self._snapshot = StateSnapshot()
        self._lock = threading.Lock()
        self._listeners: list[Listener] = []
        self._pending: deque[StateSnapshot] = deque()
        self._delivering = False

    @property
    def snapshot(self) -> StateSnapshot:
        """The current snapshot. Safe to read from any thread, no lock."""
        return self._snapshot

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        """Call ``listener(snapshot)`` on every change. Returns a canceller."""
        with self._lock:
            self._listeners.append(listener)

        def cancel() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return cancel

    def update(self, owner: Owner, **fields: Any) -> StateSnapshot:
        """Change the named fields, which ``owner`` must own."""
        return self.modify(owner, lambda _: fields)

    def modify(
        self,
        owner: Owner,
        change: Callable[[StateSnapshot], Mapping[str, Any]],
    ) -> StateSnapshot:
        """Change fields computed from the current snapshot, atomically.

        ``change`` runs under the lock, so a read-modify-write cannot lose
        an update. It must be quick and must not call back into this object.
        """
        with self._lock:
            fields = dict(change(self._snapshot))
            _check_ownership(owner, fields)
            new = dataclasses.replace(self._snapshot, **_prepare(fields))
            if new == self._snapshot:
                return self._snapshot
            self._snapshot = new
            self._pending.append(new)
            if self._delivering:
                return new
            self._delivering = True
        self._deliver()
        return new

    def _deliver(self) -> None:
        # One thread at a time drains the queue, outside the lock, so
        # listeners see snapshots in the order they were made.
        while True:
            with self._lock:
                if not self._pending:
                    self._delivering = False
                    return
                snapshot = self._pending.popleft()
                listeners = list(self._listeners)
            for listener in listeners:
                try:
                    listener(snapshot)
                except Exception:  # noqa: BLE001 - others must still run
                    logger.exception("state listener failed")


def _check_ownership(owner: Owner, fields: Mapping[str, Any]) -> None:
    if not fields:
        raise OwnershipError("an update must name at least one field")
    for name in fields:
        if name not in FIELD_OWNERS:
            raise OwnershipError(f"unknown state field: {name}")
        if FIELD_OWNERS[name] is not owner:
            raise OwnershipError(
                f"{owner.value} does not own {name} "
                f"(owner: {FIELD_OWNERS[name].value})"
            )


def _prepare(fields: Mapping[str, Any]) -> dict[str, Any]:
    prepared = dict(fields)
    for name in ("warnings", "history"):
        if name in prepared:
            prepared[name] = tuple(prepared[name])
    return prepared
