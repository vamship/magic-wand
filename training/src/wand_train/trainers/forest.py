"""The random forest trainer (``training/docs/family-forest.md``).

Trees grown with scikit-learn on the unscaled inputs. Their nodes are copied
into flat arrays that the library's numpy classifier walks.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from wand_core import normalize
from wand_core.classifiers.forest import LEAF, MODEL_FILE, ForestClassifier
from wand_train.trainers import metrics
from wand_train.trainers.base import Hyperparameter, Trainer

FAMILY = "forest"


def forest_arrays(trees: list, label_count: int) -> dict[str, np.ndarray]:
    """The arrays of ``model.npz`` from scikit-learn's fitted trees."""
    roots, features, thresholds, left, right, shares = [], [], [], [], [], []
    start = 0
    for tree in trees:
        nodes = tree.tree_
        leaf = nodes.children_left == -1
        roots.append(start)
        features.append(np.where(leaf, LEAF, nodes.feature))
        thresholds.append(np.asarray(nodes.threshold, dtype=float))
        left.append(np.where(leaf, LEAF, nodes.children_left + start))
        right.append(np.where(leaf, LEAF, nodes.children_right + start))
        values = np.asarray(nodes.value, dtype=float).reshape(
            nodes.node_count, label_count
        )
        shares.append(values / values.sum(axis=1, keepdims=True))
        start += nodes.node_count
    return {
        "roots": np.array(roots, dtype=np.int32),
        "features": np.concatenate(features).astype(np.int32),
        "thresholds": np.concatenate(thresholds),
        "leftChildren": np.concatenate(left).astype(np.int32),
        "rightChildren": np.concatenate(right).astype(np.int32),
        "shares": np.concatenate(shares),
    }


class ForestTrainer(Trainer):
    family = FAMILY
    hyperparameter_specs = (
        Hyperparameter("tree_count", "int", 300, minimum=10, maximum=2000),
        Hyperparameter("max_depth", "int", 0, minimum=0, maximum=100),
        Hyperparameter("min_samples_leaf", "int", 1, minimum=1, maximum=50),
        Hyperparameter(
            "feature_fraction", "float", 0.07, minimum=0.005, maximum=1.0
        ),
        Hyperparameter(
            "criterion", "choice", "gini", choices=("gini", "entropy")
        ),
        Hyperparameter("bootstrap", "bool", True),
    )

    def __init__(self) -> None:
        super().__init__()
        self.arrays: dict[str, np.ndarray] = {}
        self.classifier: ForestClassifier | None = None
        self.solver = None  # the fitted scikit-learn forest, kept for tests
        self.training_metrics: dict[str, float] = {}

    def fit(
        self,
        features: np.ndarray,
        labels: np.ndarray,
        hyperparameters: dict[str, Any],
        seed: int,
    ) -> None:
        # Imported when a model is fitted, not at startup.
        from sklearn.ensemble import RandomForestClassifier

        if len(self.labels) < 2:
            raise ValueError("a random forest needs at least two labels")
        index = {label: number for number, label in enumerate(self.labels)}
        targets = np.array([index[label] for label in labels], dtype=int)

        values = hyperparameters
        self.solver = RandomForestClassifier(
            n_estimators=values["tree_count"],
            max_depth=values["max_depth"] or None,
            min_samples_leaf=values["min_samples_leaf"],
            max_features=values["feature_fraction"],
            criterion=values["criterion"],
            bootstrap=values["bootstrap"],
            random_state=seed,
            n_jobs=-1,
        )
        self.solver.fit(features, targets)
        if list(self.solver.classes_) != list(range(len(self.labels))):
            raise ValueError("every label needs gestures in the training set")

        self.arrays = forest_arrays(self.solver.estimators_, len(self.labels))
        self.classifier = ForestClassifier(
            self.arrays, self.labels, normalize.DEFAULT_POINTS
        )
        depths = [tree.tree_.max_depth for tree in self.solver.estimators_]
        self.training_metrics = {
            "node_count": float(len(self.arrays["features"])),
            "mean_depth": float(np.mean(depths)),
        }

    def predict_probabilities(self, features: np.ndarray) -> np.ndarray:
        return self.classifier.predict_probabilities(features)

    def extra_metrics(self, features, labels, probabilities) -> dict:
        predicted = metrics.predicted_labels(probabilities, self.labels)
        return {
            "macro_precision": metrics.macro_precision(labels, predicted),
            "macro_recall": metrics.macro_recall(labels, predicted),
            **self.training_metrics,
        }

    def write_model(self, folder: Path) -> None:
        np.savez(Path(folder) / MODEL_FILE, **self.arrays)
