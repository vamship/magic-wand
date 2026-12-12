"""The Spell Book: spell patterns and the mock model.

A pattern is the reference path of one spell, as the normalizer's steps
(``inference/docs/design.md`` section 4.8). The mock model is a classifier of
the library's interface that matches a gesture against the patterns, so the
whole application can be tried before a trained model exists.

Reading the training data to build the patterns needs ``pyarrow``, which is
imported only by ``build_patterns``.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from wand_core import normalize
from wand_core.classifiers.base import Classifier

PATTERNS_FILE = "spell-patterns.json"
FORMAT_VERSION = 1
STEP_COUNT = normalize.DEFAULT_POINTS - 1
NUMBERS_PER_STEP = normalize.NUMBERS_PER_STEP

# The mock gives a gesture equal to a pattern at least this much confidence
# when every pattern is as far from the others as the closest pair.
MOCK_MARGIN = 18.0


class PatternsError(ValueError):
    """The patterns file is missing, unreadable or invalid."""


@dataclass(frozen=True)
class Pattern:
    """The reference path of a spell: ``steps`` has one (dx, dy) per step."""

    steps: np.ndarray
    duration_s: float


@dataclass(frozen=True)
class SpellPatterns:
    fingerprint: str
    patterns: dict[str, Pattern]

    @property
    def labels(self) -> list[str]:
        return list(self.patterns)


# --- Reading and writing -----------------------------------------------------


def load_patterns(
    path: Path, labels: Sequence[str] | None = None
) -> SpellPatterns:
    """Read the patterns file. With ``labels``, every label must be there."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise PatternsError(f"cannot read {path}: {error}") from error
    except ValueError as error:
        raise PatternsError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise PatternsError(f"{path} must hold a JSON object")
    if data.get("formatVersion") != FORMAT_VERSION:
        raise PatternsError(
            f"{path} has formatVersion {data.get('formatVersion')!r}; "
            f"this application reads version {FORMAT_VERSION}"
        )
    if data.get("normalization") != normalize.settings():
        raise PatternsError(
            f"{path} was built with normalization {data.get('normalization')}"
            f"; the library uses {normalize.settings()}. Build the patterns "
            "again"
        )
    raw = data.get("patterns")
    if not isinstance(raw, dict) or not raw:
        raise PatternsError(f"{path}: patterns must map label ids to paths")
    patterns: dict[str, Pattern] = {}
    for label, entry in raw.items():
        try:
            steps = np.asarray(entry["steps"], dtype=float)
            duration = float(entry["durationS"])
        except (KeyError, TypeError, ValueError) as error:
            raise PatternsError(
                f"{path}: pattern {label!r} needs steps and durationS"
            ) from error
        if steps.shape != (STEP_COUNT, 2):
            raise PatternsError(
                f"{path}: pattern {label!r} has steps of shape "
                f"{tuple(steps.shape)}; it needs {STEP_COUNT} pairs"
            )
        patterns[label] = Pattern(steps, duration)
    if labels is not None:
        missing = [label for label in labels if label not in patterns]
        if missing:
            raise PatternsError(
                f"{path} has no pattern for {', '.join(missing)}"
            )
    return SpellPatterns(str(data.get("fingerprint", "")), patterns)


def write_patterns(path: Path, patterns: SpellPatterns) -> None:
    data = {
        "formatVersion": FORMAT_VERSION,
        "fingerprint": patterns.fingerprint,
        "normalization": normalize.settings(),
        "patterns": {
            label: {
                "steps": np.round(pattern.steps, 5).tolist(),
                "durationS": round(pattern.duration_s, 3),
            }
            for label, pattern in patterns.patterns.items()
        },
    }
    Path(path).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


# --- Drawing -----------------------------------------------------------------


def pattern_points(pattern: Pattern) -> list[tuple[float, float]]:
    """The path of a pattern, scaled to fit the unit square.

    The aspect is kept and the path starts where its first point is. The
    result has one more point than the pattern has steps.
    """
    path = np.vstack([[0.0, 0.0], np.cumsum(pattern.steps, axis=0)])
    path -= path.min(axis=0)
    extent = float(path.max())
    if extent > 0:
        path /= extent
    return [(float(x), float(y)) for x, y in path]


# --- Building ----------------------------------------------------------------


def build_patterns(training_data: Path, labels: Sequence[str]) -> SpellPatterns:
    """Choose, for each label, the real gesture nearest the label's mean.

    The distance is measured on the steps (the shape), not the duration.
    Needs ``pyarrow``.
    """
    import pyarrow.parquet as parquet  # optional dependency

    folder = Path(training_data)
    info = json.loads((folder / "gestures.json").read_text(encoding="utf-8"))
    if info.get("normalization") != normalize.settings():
        raise PatternsError(
            f"{folder} was built with normalization "
            f"{info.get('normalization')}; the library uses "
            f"{normalize.settings()}"
        )
    table = parquet.read_table(
        folder / "gestures.parquet", columns=["label", "steps", "durationS"]
    ).to_pydict()
    rows: dict[str, list[tuple[np.ndarray, float]]] = {}
    for label, steps, duration in zip(
        table["label"], table["steps"], table["durationS"]
    ):
        rows.setdefault(label, []).append((np.asarray(steps), float(duration)))
    patterns: dict[str, Pattern] = {}
    for label in labels:
        if label not in rows:
            raise PatternsError(
                f"the training data has no gesture of {label!r}"
            )
        all_steps = np.vstack([steps for steps, _ in rows[label]])
        nearest = int(
            np.argmin(
                np.linalg.norm(all_steps - all_steps.mean(axis=0), axis=1)
            )
        )
        steps, duration = rows[label][nearest]
        pairs = steps.reshape(STEP_COUNT, NUMBERS_PER_STEP)[:, :2]
        patterns[label] = Pattern(pairs.copy(), duration)
    return SpellPatterns(str(info.get("fingerprint", "")), patterns)


# --- The mock model ----------------------------------------------------------


class MockClassifier(Classifier):
    """Matches gestures against the patterns; for trying the application.

    The distance of a gesture's steps to each pattern's, as a root mean
    square, becomes a probability by a softmax with a temperature chosen so
    that a gesture equal to a pattern gets a confidence of at least 0.9 even
    when the closest two patterns are as far apart as the closest pair.
    """

    FAMILY = "mock"

    def __init__(self, patterns: SpellPatterns):
        labels = patterns.labels
        super().__init__(
            labels, normalize.DEFAULT_POINTS, {"family": self.FAMILY}
        )
        self._templates = np.stack(
            [patterns.patterns[label].steps for label in labels]
        )
        self._temperature = self._choose_temperature()

    def _choose_temperature(self) -> float:
        count = len(self._templates)
        if count < 2:
            return 1.0
        flat = self._templates.reshape(count, -1)
        closest = min(
            _rms(flat[i] - flat[j])
            for i in range(count)
            for j in range(i + 1, count)
        )
        return max(closest, 1e-9) / math.log(MOCK_MARGIN * (count - 1))

    def predict_probabilities(self, gestures: np.ndarray) -> np.ndarray:
        batch = np.asarray(gestures, dtype=float)
        steps = batch[:, :-1].reshape(len(batch), STEP_COUNT, NUMBERS_PER_STEP)
        pairs = steps[:, :, :2].reshape(len(batch), 1, -1)
        templates = self._templates.reshape(1, len(self._templates), -1)
        distances = np.sqrt(np.mean((pairs - templates) ** 2, axis=2))
        scores = -distances / self._temperature
        scores -= scores.max(axis=1, keepdims=True)
        weights = np.exp(scores)
        return weights / weights.sum(axis=1, keepdims=True)


def _rms(values: np.ndarray) -> float:
    return float(np.sqrt(np.mean(values**2)))
