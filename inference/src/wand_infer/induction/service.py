"""The Induction Service: wand shop, attunement, training, practice.

It owns the settings the stages produce and the stage objects themselves
(``inference/docs/design.md`` section 4.5). The Capture Engine reads the
settings from the state, so every change is visible at once.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from wand_core.classifiers import Prediction
from wand_core.settings import (
    MotionSettings,
    SettingsError,
    VisionSettings,
    WorkingSettings,
    load_profile,
    profile_path,
    save_profile,
)
from wand_infer.detector import DetectorOutput
from wand_infer.induction.attunement import Attunement
from wand_infer.induction.training import TrainingGround
from wand_infer.settings import Wand, WandsSettings, load_wands
from wand_infer.state import (
    ApplicationState,
    Owner,
    PracticeAttempt,
    PracticeState,
    SettingsState,
    StateSnapshot,
)


class UnknownWandError(KeyError):
    """The wand is not in the shop."""


class UnknownSpellError(KeyError):
    """The spell is not one of the model's."""


class InductionService:
    def __init__(
        self,
        state: ApplicationState,
        config_dir: Path,
        wands: WandsSettings,
        defaults: WorkingSettings,
        get_frame: Callable[[], tuple[np.ndarray, float] | None],
        aspect_ratio: float,
        spells: list[str],
        mirror: bool = True,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._state = state
        self._config_dir = Path(config_dir)
        self._wands = wands
        self._defaults = defaults
        self._spells = list(spells)
        self._write_settings(defaults.vision, defaults.motion, "defaults")
        kwargs = {"clock": clock} if clock else {}
        self.attunement = Attunement(
            state,
            defaults.vision,
            get_frame,
            self._set_vision,
            mirror=mirror,
            **kwargs,
        )
        self.training = TrainingGround(
            state, defaults.motion, aspect_ratio, self._set_motion, mirror
        )
        self._attempt_id = 0
        state.update(Owner.INDUCTION_SERVICE, wand=None)

    # --- Settings ------------------------------------------------------------

    def _write_settings(
        self,
        vision: VisionSettings,
        motion: MotionSettings,
        source: str,
        which: str = "both",
        profile: str | None = None,
    ) -> None:
        def change(snapshot: StateSnapshot) -> dict[str, Any]:
            old = snapshot.settings
            return {
                "settings": SettingsState(
                    vision,
                    motion,
                    source
                    if which in ("both", "vision")
                    else old.vision_source,
                    source
                    if which in ("both", "motion")
                    else old.motion_source,
                    profile,
                )
            }

        self._state.modify(Owner.INDUCTION_SERVICE, change)

    def _set_vision(self, vision: VisionSettings) -> None:
        motion = self._state.snapshot.settings.motion
        self._write_settings(vision, motion, "attunement", "vision")

    def _set_motion(self, motion: MotionSettings) -> None:
        vision = self._state.snapshot.settings.vision
        self._write_settings(vision, motion, "training", "motion")

    # --- Wand shop -----------------------------------------------------------

    def wands(self) -> list[Wand]:
        return list(self._wands.wands)

    def has_calibration(self, wand_id: str) -> bool:
        """Whether the wand has a saved calibration (a profile of its id)."""
        try:
            return profile_path(self._config_dir, wand_id).exists()
        except SettingsError:
            return False

    def keep_settings(self) -> Path:
        """Keep the settings in force as the chosen wand's calibration."""
        wand = self._state.snapshot.wand
        if wand is None:
            raise UnknownWandError("no wand is chosen")
        return self.save_profile(wand)

    def reload_wands(self) -> None:
        """Read the wands again (after one was registered)."""
        self._wands = load_wands(self._config_dir)

    def choose_wand(self, wand_id: str) -> Wand:
        """Choose a wand: its vision settings replace the current ones and
        the later stages start afresh."""
        wand = self._wands.get(wand_id)
        if wand is None:
            raise UnknownWandError(wand_id)
        if self.has_calibration(wand.id):
            saved = load_profile(self._config_dir, wand.id)
            vision, motion = saved.vision, saved.motion
            self._write_settings(vision, motion, f"profile:{wand.id}")
        else:
            vision = wand.vision_settings(self._defaults.vision)
            motion = self._defaults.motion
            self._write_settings(vision, motion, f"wand:{wand.id}")
        self.attunement.set_base(vision)
        self.attunement.reset()
        self.training.reset()
        self._state.update(Owner.INDUCTION_SERVICE, wand=wand.id)
        return wand

    # --- Stages --------------------------------------------------------------

    def enter(self, stage: str) -> None:
        """Entering a stage starts it afresh."""
        if stage == "attunement":
            self.attunement.reset()
        elif stage == "training_ground":
            self.training.reset()
        elif stage == "practice_hall":
            self.choose_practice(None)

    def on_frame(self, output: DetectorOutput) -> dict[str, Any] | None:
        """The engine's frame hook: feeds the stages."""
        self.attunement.on_frame(output.detection)
        return self.training.on_frame(output.detection)

    # --- Profiles ------------------------------------------------------------

    def save_profile(self, name: str) -> Path:
        settings = self._state.snapshot.settings
        working = WorkingSettings(
            vision=VisionSettings.model_validate(settings.vision.model_dump()),
            motion=MotionSettings.model_validate(settings.motion.model_dump()),
        )
        path = save_profile(self._config_dir, name, working)
        self._state.modify(
            Owner.INDUCTION_SERVICE,
            lambda s: {"settings": _with_profile(s.settings, name)},
        )
        return path

    def load_profile(self, name: str) -> None:
        loaded = load_profile(self._config_dir, name)
        self._write_settings(
            loaded.vision, loaded.motion, f"profile:{name}", profile=name
        )
        self.attunement.set_base(loaded.vision)

    # --- Practice Hall -------------------------------------------------------

    def choose_practice(self, label: str | None) -> None:
        if label is not None and label not in self._spells:
            raise UnknownSpellError(label)
        self._state.update(
            Owner.INDUCTION_SERVICE,
            practice=PracticeState(chosen=label, attempt=None),
        )

    def on_prediction(self, prediction: Prediction, labels: list[str]) -> None:
        """Record how an attempt went (the Run Service passes each one)."""
        chosen = self._state.snapshot.practice.chosen
        if chosen is None or chosen not in labels:
            return
        scores = prediction.probabilities
        index = labels.index(chosen)
        self._attempt_id += 1
        attempt = PracticeAttempt(
            id=self._attempt_id,
            spell=chosen,
            chosen_confidence=float(scores[index]),
            favored=prediction.label,
            favored_confidence=float(prediction.confidence),
        )
        self._state.update(
            Owner.INDUCTION_SERVICE,
            practice=PracticeState(chosen=chosen, attempt=attempt),
        )


def _with_profile(settings: SettingsState, name: str) -> SettingsState:
    return SettingsState(
        settings.vision,
        settings.motion,
        settings.vision_source,
        settings.motion_source,
        name,
    )
