"""The SVM family (``training/docs/family-svm.md`` section 7).

A saved SVM is a folder with ``classifier.json`` and ``model.npz``. The
pairwise (one-versus-one) decision values and the calibration that turns them
into probabilities are computed with numpy only, so loading needs no machine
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

FAMILY = "svm"
MODEL_FILE = "model.npz"
KERNELS = ("rbf", "poly", "linear")


class SvmClassifier(Classifier):
    """Pairwise SVMs with their scaling and calibration."""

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
        self.support_vectors = model["supportVectors"]
        self.support_counts = model["supportCounts"]
        self.dual_coefficients = model["dualCoefficients"]
        self.intercepts = model["intercepts"]
        self.kernel = model["kernel"]
        self.gamma = model["gamma"]
        self.coef0 = model["coef0"]
        self.degree = model["degree"]
        self.calibration_weights = model["calibrationWeights"]
        self.calibration_biases = model["calibrationBiases"]
        self._starts = np.concatenate(([0], np.cumsum(self.support_counts)))
        self._squared_norms = np.sum(self.support_vectors**2, axis=1)

    def kernel_matrix(self, scaled: np.ndarray) -> np.ndarray:
        """The kernel between each scaled gesture and each support vector."""
        products = scaled @ self.support_vectors.T
        if self.kernel == "linear":
            return products
        if self.kernel == "poly":
            return (self.gamma * products + self.coef0) ** self.degree
        distances = (
            np.sum(scaled**2, axis=1)[:, None]
            + self._squared_norms[None, :]
            - 2.0 * products
        )
        return np.exp(-self.gamma * np.maximum(distances, 0.0))

    def decision_values(self, gestures: np.ndarray) -> np.ndarray:
        """One column per pair of labels, for a 2-D array of gestures.

        Pairs are in the order (0, 1), (0, 2), ..., (1, 2), ...
        """
        scaled = (np.asarray(gestures, dtype=float) - self.means) / (
            self.deviations
        )
        kernel = self.kernel_matrix(scaled)
        starts = self._starts
        columns = []
        pair = 0
        count = len(self.labels)
        for first in range(count):
            first_rows = slice(starts[first], starts[first + 1])
            for second in range(first + 1, count):
                second_rows = slice(starts[second], starts[second + 1])
                columns.append(
                    kernel[:, first_rows]
                    @ self.dual_coefficients[second - 1, first_rows]
                    + kernel[:, second_rows]
                    @ self.dual_coefficients[first, second_rows]
                    + self.intercepts[pair]
                )
                pair += 1
        return np.stack(columns, axis=1)

    def predict_probabilities(self, gestures: np.ndarray) -> np.ndarray:
        scores = (
            self.decision_values(gestures) @ self.calibration_weights
            + self.calibration_biases
        )
        scores = scores - scores.max(axis=1, keepdims=True)
        exponentials = np.exp(scores)
        return exponentials / exponentials.sum(axis=1, keepdims=True)


def check_arrays(
    arrays: dict[str, np.ndarray], label_count: int, points: int
) -> dict:
    """Check the arrays of a model and return them in usable form."""
    if label_count < 2:
        raise InvalidClassifierFileError(
            f"an SVM needs at least two labels, got {label_count}"
        )
    size = output_size(points)
    pairs = label_count * (label_count - 1) // 2
    model = {
        "means": _array(arrays, "means", (size,)),
        "deviations": _array(arrays, "deviations", (size,)),
    }
    if np.any(model["deviations"] == 0):
        raise InvalidClassifierFileError("deviations must not contain zero")

    vectors = _array(arrays, "supportVectors", None)
    if vectors.ndim != 2 or vectors.shape[1] != size:
        raise InvalidClassifierFileError(
            f"supportVectors must have {size} columns (one per input), "
            f"got shape {vectors.shape}"
        )
    support = vectors.shape[0]
    model["supportVectors"] = vectors
    model["supportCounts"] = _counts(arrays, label_count, support)
    model["dualCoefficients"] = _array(
        arrays, "dualCoefficients", (label_count - 1, support)
    )
    model["intercepts"] = _array(arrays, "intercepts", (pairs,))
    model["calibrationWeights"] = _array(
        arrays, "calibrationWeights", (pairs, label_count)
    )
    model["calibrationBiases"] = _array(
        arrays, "calibrationBiases", (label_count,)
    )

    model["kernel"] = _kernel(arrays)
    model["gamma"] = _scalar(arrays, "gamma")
    if model["gamma"] <= 0:
        raise InvalidClassifierFileError(
            f"gamma must be above zero, got {model['gamma']}"
        )
    model["coef0"] = _scalar(arrays, "coef0")
    degree = _scalar(arrays, "degree")
    if degree < 1 or degree != int(degree):
        raise InvalidClassifierFileError(
            f"degree must be an integer of at least 1, got {degree}"
        )
    model["degree"] = int(degree)
    return model


def _array(arrays, name: str, shape: tuple | None) -> np.ndarray:
    if name not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks {name!r}")
    array = np.asarray(arrays[name])
    if array.dtype.kind not in "fiu":
        raise InvalidClassifierFileError(f"{name} is not a number array")
    if shape is not None and array.shape != shape:
        raise InvalidClassifierFileError(
            f"{name} must have shape {shape}, got {array.shape}"
        )
    return array.astype(float)


def _scalar(arrays, name: str) -> float:
    value = _array(arrays, name, ())
    if not np.isfinite(value):
        raise InvalidClassifierFileError(f"{name} must be a finite number")
    return float(value.item())


def _counts(arrays, label_count: int, support: int) -> np.ndarray:
    counts = _array(arrays, "supportCounts", (label_count,))
    if np.any(counts < 0) or np.any(counts != np.round(counts)):
        raise InvalidClassifierFileError(
            "supportCounts must be integers of at least zero"
        )
    counts = counts.astype(int)
    if counts.sum() != support:
        raise InvalidClassifierFileError(
            f"supportCounts sum to {counts.sum()} but there are {support} "
            "support vectors"
        )
    return counts


def _kernel(arrays) -> str:
    if "kernel" not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks 'kernel'")
    array = np.asarray(arrays["kernel"])
    name = str(array.item()) if array.shape == () else ""
    if name not in KERNELS:
        raise InvalidClassifierFileError(
            f"unknown kernel {name!r} (known: {', '.join(KERNELS)})"
        )
    return name


def load_svm(folder: Path, description: ClassifierDescription) -> Classifier:
    """Load the SVM in ``folder`` (the loader of the family)."""
    path = Path(folder) / MODEL_FILE
    if not path.is_file():
        raise InvalidClassifierFileError(f"{path} does not exist")
    try:
        with np.load(path, allow_pickle=False) as data:
            arrays = {name: data[name] for name in data.files}
    except (OSError, ValueError) as error:
        raise InvalidClassifierFileError(f"cannot read {path}: {error}")
    return SvmClassifier(
        arrays, description.labels, description.points, description.extra
    )


register_family(FAMILY, load_svm)
