"""The lists the Gate and the Wand Shop show (design section 4.4).

Cameras, models and profiles. Listing cameras opens every camera in turn, so
it is done once and again only when asked.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from wand_core import classifiers
from wand_core.classifiers import Classifier, ClassifierError
from wand_core.classifiers.files import CLASSIFIER_FILE, read_description
from wand_core.settings import PROFILES_FOLDER
from wand_core.sources import CameraInfo, list_cameras
from wand_infer import spellbook
from wand_infer.settings import MOCK_MODEL


class ModelNotUsableError(Exception):
    """The chosen model cannot be loaded; the message says why."""


@dataclass(frozen=True)
class ModelInfo:
    """One model of the list. ``accuracy`` is absent when it is unknown."""

    id: str
    family: str
    labels: tuple[str, ...]
    accuracy: float | None
    usable: bool
    reason: str | None = None
    mock: bool = False


class Catalog:
    def __init__(
        self,
        config_dir: Path,
        models_location: Path,
        camera_lister: Callable[[], list[CameraInfo]] = list_cameras,
    ) -> None:
        self._config_dir = Path(config_dir)
        self._models_location = Path(models_location)
        self._camera_lister = camera_lister
        self._cameras: list[CameraInfo] | None = None

    # --- Cameras -------------------------------------------------------------

    def cameras(self, refresh: bool = False) -> list[CameraInfo]:
        """The cameras found; read again only when ``refresh`` is true."""
        if self._cameras is None or refresh:
            self._cameras = list(self._camera_lister())
        return self._cameras

    # --- Models --------------------------------------------------------------

    @property
    def patterns_path(self) -> Path:
        return self._config_dir / spellbook.PATTERNS_FILE

    def models(self) -> list[ModelInfo]:
        """The mock model, then every model folder, by family and id."""
        listed = [self._mock_info()]
        if self._models_location.is_dir():
            for folder in self._model_folders():
                listed.append(self._folder_info(folder))
        return listed

    def _model_folders(self) -> list[Path]:
        folders = []
        for family in sorted(self._models_location.iterdir()):
            if not family.is_dir():
                continue
            for folder in sorted(family.iterdir()):
                if (folder / CLASSIFIER_FILE).is_file():
                    folders.append(folder)
        return folders

    def _mock_info(self) -> ModelInfo:
        try:
            patterns = spellbook.load_patterns(self.patterns_path)
        except spellbook.PatternsError as error:
            return ModelInfo(
                MOCK_MODEL, "mock", (), None, False, str(error), mock=True
            )
        return ModelInfo(
            MOCK_MODEL, "mock", tuple(patterns.labels), None, True, mock=True
        )

    def _folder_info(self, folder: Path) -> ModelInfo:
        model_id, family = folder.name, folder.parent.name
        try:
            description = read_description(folder)
        except ClassifierError as error:
            return ModelInfo(model_id, family, (), None, False, str(error))
        metrics = description.extra.get("metrics")
        accuracy = (
            metrics.get("accuracy") if isinstance(metrics, dict) else None
        )
        try:
            classifiers.load(folder)
        except ClassifierError as error:
            reason = str(error)
        else:
            reason = None
        return ModelInfo(
            model_id,
            description.family,
            description.labels,
            accuracy if isinstance(accuracy, (int, float)) else None,
            reason is None,
            reason,
        )

    def load_model(self, model_id: str) -> Classifier:
        """Load a usable model, or the mock. Raises ``ModelNotUsableError``."""
        if model_id == MOCK_MODEL:
            try:
                patterns = spellbook.load_patterns(self.patterns_path)
            except spellbook.PatternsError as error:
                raise ModelNotUsableError(str(error)) from error
            return spellbook.MockClassifier(patterns)
        for info in self.models():
            if info.id == model_id and not info.mock:
                if not info.usable:
                    raise ModelNotUsableError(
                        f"model {model_id!r} cannot be used: {info.reason}"
                    )
                return classifiers.load(
                    self._models_location / info.family / info.id
                )
        raise ModelNotUsableError(f"there is no model {model_id!r}")

    # --- Profiles ------------------------------------------------------------

    def profiles(self) -> list[str]:
        folder = self._config_dir / PROFILES_FOLDER
        if not folder.is_dir():
            return []
        return sorted(path.stem for path in folder.glob("*.yaml"))
