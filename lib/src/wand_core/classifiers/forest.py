"""The random forest family (``training/docs/family-forest.md`` section 7).

A saved forest is a folder with ``classifier.json`` and ``model.npz``: the
nodes of all trees as flat arrays. Prediction walks every tree one level at
a time with numpy only, so loading needs no machine learning library.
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

FAMILY = "forest"
MODEL_FILE = "model.npz"
LEAF = -1
SHARE_TOLERANCE = 1e-6
BATCH_ROWS = 256  # gestures walked at once, to bound the memory used


class ForestClassifier(Classifier):
    """Decision trees whose leaf shares are averaged."""

    def __init__(
        self,
        arrays: dict[str, np.ndarray],
        labels: Sequence[str],
        points: int,
        info: dict | None = None,
    ):
        super().__init__(labels, points, info or {})
        model = check_arrays(arrays, len(self.labels), points)
        self.roots = model["roots"]
        self.features = model["features"]
        self.thresholds = model["thresholds"]
        self.left_children = model["leftChildren"]
        self.right_children = model["rightChildren"]
        self.shares = model["shares"]

    def leaves(self, gestures: np.ndarray) -> np.ndarray:
        """The leaf each tree reaches, one row per gesture."""
        # The solver compares single-precision values with the thresholds.
        values = np.asarray(gestures, dtype=np.float32)
        nodes = np.repeat(self.roots[None, :], len(values), axis=0)
        rows = np.arange(len(values))[:, None]
        while True:
            features = self.features[nodes]
            active = features != LEAF
            if not active.any():
                return nodes
            chosen = values[rows, np.where(active, features, 0)]
            left = chosen <= self.thresholds[nodes]
            following = np.where(
                left, self.left_children[nodes], self.right_children[nodes]
            )
            nodes = np.where(active, following, nodes)

    def predict_probabilities(self, gestures: np.ndarray) -> np.ndarray:
        gestures = np.asarray(gestures)
        parts = [
            self.shares[self.leaves(gestures[start : start + BATCH_ROWS])].mean(
                axis=1
            )
            for start in range(0, len(gestures), BATCH_ROWS)
        ]
        if not parts:
            return np.zeros((0, len(self.labels)))
        return np.concatenate(parts)


def check_arrays(
    arrays: dict[str, np.ndarray], label_count: int, points: int
) -> dict:
    """Check that the arrays form trees and return them in usable form."""
    if label_count < 2:
        raise InvalidClassifierFileError(
            f"a random forest needs at least two labels, got {label_count}"
        )
    size = output_size(points)
    roots = _integers(arrays, "roots", None)
    if roots.ndim != 1 or len(roots) == 0:
        raise InvalidClassifierFileError(
            "roots must be a list of at least one tree"
        )
    features = _integers(arrays, "features", None)
    if features.ndim != 1:
        raise InvalidClassifierFileError("features must be one-dimensional")
    count = len(features)
    model = {
        "roots": roots,
        "features": features,
        "thresholds": _numbers(arrays, "thresholds", (count,)),
        "leftChildren": _integers(arrays, "leftChildren", (count,)),
        "rightChildren": _integers(arrays, "rightChildren", (count,)),
        "shares": _numbers(arrays, "shares", (count, label_count)),
    }
    _check_trees(model, size)
    shares = model["shares"]
    if np.any(shares < 0):
        raise InvalidClassifierFileError("shares must not be negative")
    if np.any(np.abs(shares.sum(axis=1) - 1.0) > SHARE_TOLERANCE):
        raise InvalidClassifierFileError("every row of shares must sum to 1")
    return model


def _check_trees(model: dict, size: int) -> None:
    roots, features = model["roots"], model["features"]
    left, right = model["leftChildren"], model["rightChildren"]
    count = len(features)
    if roots[0] != 0 or np.any(np.diff(roots) <= 0) or roots[-1] >= count:
        raise InvalidClassifierFileError(
            "roots must start at 0, increase, and be node numbers "
            f"below {count}"
        )
    # Each node's tree ends where the next tree's root is.
    ends = np.repeat(
        np.append(roots[1:], count), np.diff(np.append(roots, count))
    )
    nodes = np.arange(count)
    leaf = features == LEAF
    if np.any((left[leaf] != LEAF) | (right[leaf] != LEAF)):
        raise InvalidClassifierFileError(
            "a leaf (input -1) must have children -1"
        )
    inner = ~leaf
    if np.any((features[inner] < 0) | (features[inner] >= size)):
        raise InvalidClassifierFileError(
            f"the input of a node must be -1 or from 0 to {size - 1}"
        )
    for children, name in ((left, "leftChildren"), (right, "rightChildren")):
        inside = (children > nodes) & (children < ends)
        if not np.all(inside[inner]):
            raise InvalidClassifierFileError(
                f"{name}: a child must come after its node, in the same tree"
            )
    if not np.all(np.isfinite(model["thresholds"][inner])):
        raise InvalidClassifierFileError("thresholds must be finite numbers")


def _present(arrays, name: str) -> np.ndarray:
    if name not in arrays:
        raise InvalidClassifierFileError(f"{MODEL_FILE} lacks {name!r}")
    return np.asarray(arrays[name])


def _integers(arrays, name: str, shape: tuple | None) -> np.ndarray:
    array = _present(arrays, name)
    if array.dtype.kind not in "iu":
        raise InvalidClassifierFileError(f"{name} must be integers")
    if shape is not None and array.shape != shape:
        raise InvalidClassifierFileError(
            f"{name} must have shape {shape}, got {array.shape}"
        )
    return array.astype(np.int64)


def _numbers(arrays, name: str, shape: tuple) -> np.ndarray:
    array = _present(arrays, name)
    if array.dtype.kind not in "fiu":
        raise InvalidClassifierFileError(f"{name} is not a number array")
    if array.shape != shape:
        raise InvalidClassifierFileError(
            f"{name} must have shape {shape}, got {array.shape}"
        )
    return array.astype(float)


def load_forest(folder: Path, description: ClassifierDescription) -> Classifier:
    """Load the random forest in ``folder`` (the loader of the family)."""
    path = Path(folder) / MODEL_FILE
    if not path.is_file():
        raise InvalidClassifierFileError(f"{path} does not exist")
    try:
        with np.load(path, allow_pickle=False) as data:
            arrays = {name: data[name] for name in data.files}
    except (OSError, ValueError) as error:
        raise InvalidClassifierFileError(f"cannot read {path}: {error}")
    return ForestClassifier(
        arrays, description.labels, description.points, description.extra
    )


register_family(FAMILY, load_forest)
