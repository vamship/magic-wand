"""The MLP family (``training/docs/family-mlp.md`` section 7).

A saved MLP is a folder with ``classifier.json`` and ``model.npz``. The
network is evaluated with numpy only, so loading needs no neural network
library.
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

FAMILY = "mlp"
MODEL_FILE = "model.npz"

ACTIVATIONS = {
    "relu": lambda values: np.maximum(values, 0.0),
    "tanh": np.tanh,
}


class MlpClassifier(Classifier):
    """A multilayer perceptron with the scaling it was trained with."""

    def __init__(
        self,
        arrays: dict[str, np.ndarray],
        labels: Sequence[str],
        points: int,
        info: dict | None = None,
    ):
        super().__init__(labels, points, info or {})
        self.means, self.deviations, self.layers, self.activation = (
            check_arrays(arrays, len(labels), points)
        )
        self._activate = ACTIVATIONS[self.activation]

    def predict_probabilities(self, gestures: np.ndarray) -> np.ndarray:
        values = (gestures - self.means) / self.deviations
        for weights, biases in self.layers[:-1]:
            values = self._activate(values @ weights + biases)
        weights, biases = self.layers[-1]
        scores = values @ weights + biases
        scores = scores - scores.max(axis=1, keepdims=True)
        exponentials = np.exp(scores)
        return exponentials / exponentials.sum(axis=1, keepdims=True)


def check_arrays(
    arrays: dict[str, np.ndarray], label_count: int, points: int
) -> tuple[np.ndarray, np.ndarray, list, str]:
    """Check the arrays of a model and return them in usable form."""
    size = output_size(points)
    means = _array(arrays, "means", (size,))
    deviations = _array(arrays, "deviations", (size,))
    if np.any(deviations == 0):
        raise InvalidClassifierFileError("deviations must not contain zero")
    activation = _activation(arrays)

    layers = []
    inputs = size
    index = 0
    while f"weights{index}" in arrays:
        weights = _array(arrays, f"weights{index}", None)
        if weights.ndim != 2 or weights.shape[0] != inputs:
            raise InvalidClassifierFileError(
                f"weights{index} must have {inputs} rows (one per input), "
                f"got shape {weights.shape}"
            )
        biases = _array(arrays, f"biases{index}", (weights.shape[1],))
        layers.append((weights, biases))
        inputs = weights.shape[1]
        index += 1
    if not layers:
        raise InvalidClassifierFileError("the model has no layers")
    if f"biases{index}" in arrays:
        raise InvalidClassifierFileError(f"biases{index} has no weights{index}")
    if inputs != label_count:
        raise InvalidClassifierFileError(
            f"the last layer has {inputs} outputs but there are "
            f"{label_count} labels"
        )
    return means, deviations, layers, activation


def _array(arrays, name: str, shape: tuple | None) -> np.ndarray:
    if name not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks {name!r}")
    array = np.asarray(arrays[name])
    if array.dtype.kind not in "fi":
        raise InvalidClassifierFileError(f"{name} is not a number array")
    if shape is not None and array.shape != shape:
        raise InvalidClassifierFileError(
            f"{name} must have shape {shape}, got {array.shape}"
        )
    return array.astype(float)


def _activation(arrays) -> str:
    if "activation" not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks 'activation'")
    name = str(np.asarray(arrays["activation"]))
    if name not in ACTIVATIONS:
        raise InvalidClassifierFileError(
            f"unknown activation {name!r} (known: {', '.join(ACTIVATIONS)})"
        )
    return name


def load_mlp(folder: Path, description: ClassifierDescription) -> Classifier:
    """Load the MLP in ``folder`` (the loader of the family)."""
    path = Path(folder) / MODEL_FILE
    if not path.is_file():
        raise InvalidClassifierFileError(f"{path} does not exist")
    try:
        with np.load(path, allow_pickle=False) as data:
            arrays = {name: data[name] for name in data.files}
    except (OSError, ValueError) as error:
        raise InvalidClassifierFileError(f"cannot read {path}: {error}")
    return MlpClassifier(
        arrays, description.labels, description.points, description.extra
    )


register_family(FAMILY, load_mlp)
