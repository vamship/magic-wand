"""The logistic regression family (``training/docs/family-logreg.md`` 7).

A saved model is a folder with ``classifier.json`` and ``model.npz``: the
scaling, one column of weights per label and the biases. Prediction is a
matrix product and a softmax with numpy only, so loading needs no machine
learning library.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from wand_core.classifiers.base import Classifier
from wand_core.classifiers.errors import InvalidClassifierFileError
from wand_core.classifiers.files import ClassifierDescription
from wand_core.classifiers.registry import register_family
from wand_core.normalize import output_size

FAMILY = "logreg"
MODEL_FILE = "model.npz"


class LogregClassifier(Classifier):
    """A multinomial logistic regression with its scaling."""

    def __init__(
        self,
        arrays: dict[str, np.ndarray],
        labels: Sequence[str],
        points: int,
        info: dict | None = None,
    ):
        super().__init__(labels, points, info or {})
        model = check_arrays(arrays, len(self.labels), points)
        self.means = model["means"]
        self.deviations = model["deviations"]
        self.weights = model["weights"]
        self.biases = model["biases"]

    def scores(self, gestures: np.ndarray) -> np.ndarray:
        """One score per label, for a 2-D array of gestures."""
        scaled = (np.asarray(gestures, dtype=float) - self.means) / (
            self.deviations
        )
        return scaled @ self.weights + self.biases

    def predict_probabilities(self, gestures: np.ndarray) -> np.ndarray:
        scores = self.scores(gestures)
        scores = scores - scores.max(axis=1, keepdims=True)
        exponentials = np.exp(scores)
        return exponentials / exponentials.sum(axis=1, keepdims=True)


def check_arrays(
    arrays: dict[str, np.ndarray], label_count: int, points: int
) -> dict:
    """Check the arrays of a model and return them in usable form."""
    if label_count < 2:
        raise InvalidClassifierFileError(
            "a logistic regression needs at least two labels, "
            f"got {label_count}"
        )
    size = output_size(points)
    model = {
        "means": _array(arrays, "means", (size,)),
        "deviations": _array(arrays, "deviations", (size,)),
        "weights": _array(arrays, "weights", (size, label_count)),
        "biases": _array(arrays, "biases", (label_count,)),
    }
    if np.any(model["deviations"] == 0):
        raise InvalidClassifierFileError("deviations must not contain zero")
    return model


def _array(arrays, name: str, shape: tuple) -> np.ndarray:
    if name not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks {name!r}")
    array = np.asarray(arrays[name])
    if array.dtype.kind not in "fiu":
        raise InvalidClassifierFileError(f"{name} is not a number array")
    if array.shape != shape:
        raise InvalidClassifierFileError(
            f"{name} must have shape {shape}, got {array.shape}"
        )
    return array.astype(float)


def load_logreg(folder: Path, description: ClassifierDescription) -> Classifier:
    """Load the logistic regression in ``folder`` (the family's loader)."""
    path = Path(folder) / MODEL_FILE
    if not path.is_file():
        raise InvalidClassifierFileError(f"{path} does not exist")
    try:
        with np.load(path, allow_pickle=False) as data:
            arrays = {name: data[name] for name in data.files}
    except (OSError, ValueError) as error:
        raise InvalidClassifierFileError(f"cannot read {path}: {error}")
    return LogregClassifier(
        arrays, description.labels, description.points, description.extra
    )


register_family(FAMILY, load_logreg)
