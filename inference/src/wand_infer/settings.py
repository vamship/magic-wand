"""Configuration of the inference application.

Loads ``config/inference.yaml``, ``config/wands.yaml`` and
``config/actions.yaml`` (``inference/docs/design.md`` section 5.4). Keys are
camel case in the files and snake case here. Every file may have a
``*.local.yaml`` override beside it.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pydantic import ValidationError, model_validator

from wand_core.settings import (
    SettingsError,
    SettingsModel,
    VisionSettings,
    in_range,
    load_settings,
    positive,
    read_yaml,
    validate,
)

INFERENCE_FILE = "inference.yaml"
WANDS_FILE = "wands.yaml"
WANDS_LOCAL_FILE = "wands.local.yaml"
ACTIONS_FILE = "actions.yaml"
LABELS_FILE = "labels.yaml"

EFFECTS = ("sparkle", "flash", "ripple", "none")
SOUNDS = ("chime", "shimmer", "whoosh", "bell")
MOCK_MODEL = "mock"

_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _check_color(key: str, value: str) -> None:
    if not _COLOR.match(value):
        raise ValueError(
            f"{key} must be a hex color like #ffd166, got {value!r}"
        )


# --- inference.yaml -----------------------------------------------------------


class ServerSettings(SettingsModel):
    host: str = "127.0.0.1"
    port: int = 8001

    @model_validator(mode="after")
    def _check(self) -> ServerSettings:
        in_range("server.port", self.port, 1, 65535)
        return self


class CameraSettings(SettingsModel):
    index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30

    @model_validator(mode="after")
    def _check(self) -> CameraSettings:
        in_range("camera.index", self.index, 0, 1000)
        positive("camera.width", self.width)
        positive("camera.height", self.height)
        positive("camera.fps", self.fps)
        return self


class InferenceSettings(SettingsModel):
    models_location: str = "models"
    model: str | None = MOCK_MODEL
    profile: str | None = None
    server: ServerSettings = ServerSettings()
    camera: CameraSettings = CameraSettings()
    mirror_preview: bool = True
    history_size: int = 10

    @model_validator(mode="after")
    def _check(self) -> InferenceSettings:
        if not self.models_location:
            raise ValueError("modelsLocation must not be empty")
        in_range("historySize", self.history_size, 1, 1000)
        return self


# --- wands.yaml ---------------------------------------------------------------


class Wand(SettingsModel):
    """A choice of the Wand Shop: a ball color and its starting settings.

    ``vision`` holds only the vision settings that differ from the defaults.
    """

    id: str
    name: str
    description: str = ""
    color: str
    ball_color: str | None = None  # pink, blue, ...; for registered wands
    vision: dict[str, Any] = {}

    @model_validator(mode="after")
    def _check(self) -> Wand:
        if not self.id:
            raise ValueError("id must not be empty")
        if not self.name:
            raise ValueError("name must not be empty")
        _check_color("color", self.color)
        try:
            VisionSettings.model_validate(self.vision)
        except ValidationError as error:
            problems = "; ".join(
                f"vision.{'.'.join(str(p) for p in e['loc'])}: {e['msg']}"
                for e in error.errors()
            )
            raise ValueError(problems) from error
        return self

    def vision_settings(self, base: VisionSettings) -> VisionSettings:
        """The vision settings of this wand over ``base``."""
        return VisionSettings.model_validate(
            {**base.model_dump(), **self.vision}
        )


class WandsSettings(SettingsModel):
    wands: list[Wand]

    @model_validator(mode="after")
    def _check(self) -> WandsSettings:
        seen: set[str] = set()
        for wand in self.wands:
            if wand.id in seen:
                raise ValueError(f"wands: duplicate id {wand.id!r}")
            seen.add(wand.id)
        if not self.wands:
            raise ValueError("wands must list at least one wand")
        return self

    def get(self, wand_id: str) -> Wand | None:
        return next((w for w in self.wands if w.id == wand_id), None)


# --- actions.yaml -------------------------------------------------------------


class Action(SettingsModel):
    effect: str
    color: str
    text: str | None = None
    sound: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Action:
        if self.effect not in EFFECTS:
            raise ValueError(
                f"effect must be one of {', '.join(EFFECTS)}, got "
                f"{self.effect!r}"
            )
        _check_color("color", self.color)
        if self.sound is not None and self.sound not in SOUNDS:
            raise ValueError(
                f"sound must be null or one of {', '.join(SOUNDS)}, got "
                f"{self.sound!r}"
            )
        return self


class ThresholdRange(SettingsModel):
    min: float = 0.40
    max: float = 0.95

    @model_validator(mode="after")
    def _check(self) -> ThresholdRange:
        in_range("thresholdRange.min", self.min, 0, 1)
        in_range("thresholdRange.max", self.max, 0, 1)
        if not self.min < self.max:
            raise ValueError(
                f"thresholdRange.min ({self.min}) must be below "
                f"thresholdRange.max ({self.max})"
            )
        return self


class ActionsSettings(SettingsModel):
    strictness: float
    threshold_range: ThresholdRange = ThresholdRange()
    default: Action
    spells: dict[str, Action] = {}

    @model_validator(mode="after")
    def _check(self) -> ActionsSettings:
        in_range("strictness", self.strictness, 0, 1)
        return self

    def action_for(self, label_id: str) -> Action:
        """The entry of a spell, or the default entry."""
        return self.spells.get(label_id, self.default)

    def threshold_for(self, strictness: float) -> float:
        """The confidence threshold that a strictness gives."""
        in_range("strictness", strictness, 0, 1)
        low, high = self.threshold_range.min, self.threshold_range.max
        return low + strictness * (high - low)


# --- Loading -----------------------------------------------------------------


def load_inference_settings(config_dir: Path) -> InferenceSettings:
    path = Path(config_dir) / INFERENCE_FILE
    if not path.exists():
        return InferenceSettings()
    return load_settings(InferenceSettings, path)


def load_wands(config_dir: Path) -> WandsSettings:
    """The wands of ``wands.yaml``, then those the wizard registered in
    ``wands.local.yaml`` (which add to the list and do not replace it)."""
    path = Path(config_dir) / WANDS_FILE
    data = read_yaml(path)
    local = Path(config_dir) / WANDS_LOCAL_FILE
    if local.exists():
        extra = read_yaml(local).get("wands") or []
        data = {**data, "wands": [*(data.get("wands") or []), *extra]}
    return validate(WandsSettings, data, source=str(path))


def load_actions(config_dir: Path) -> ActionsSettings:
    return load_settings(ActionsSettings, Path(config_dir) / ACTIONS_FILE)


def load_labels(config_dir: Path) -> dict[str, str]:
    """The spell labels of ``labels.yaml`` as ``{id: display name}``."""
    path = Path(config_dir) / LABELS_FILE
    entries = read_yaml(path).get("labels")
    if not isinstance(entries, list):
        raise SettingsError(f"{path}: labels must be a list")
    labels: dict[str, str] = {}
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or not entry.get("id")
            or not entry.get("name")
        ):
            raise SettingsError(f"{path}: each label needs an id and a name")
        labels[str(entry["id"])] = str(entry["name"])
    return labels


def label_warnings(actions: ActionsSettings, label_ids: list[str]) -> list[str]:
    """Warnings for labels without an action and actions without a label."""
    warnings = [
        f"the spell {label!r} has no entry in {ACTIONS_FILE}; "
        "the default action is used"
        for label in label_ids
        if label not in actions.spells
    ]
    warnings += [
        f"{ACTIONS_FILE} has an entry for {spell!r}, which is not a spell "
        "of the model"
        for spell in actions.spells
        if spell not in label_ids
    ]
    return warnings
