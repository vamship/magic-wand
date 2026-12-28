"""The logistic regression trainer (``training/docs/family-logreg.md``).

A multinomial logistic regression with an L2 penalty, fitted with
scikit-learn on standardized inputs. The model is saved as plain arrays that
the library's numpy classifier evaluates.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

import numpy as np

from wand_core import normalize
from wand_core.classifiers.logreg import MODEL_FILE, LogregClassifier
from wand_train.trainers import metrics
from wand_train.trainers.base import Hyperparameter, Trainer
from wand_train.trainers.svm import calibration_penalty

FAMILY = "logreg"
MIN_DEVIATION = 1e-12


class LogregTrainer(Trainer):
    family = FAMILY
    hyperparameter_specs = (
        Hyperparameter("c", "float", 1.0, minimum=0.0001, maximum=1000.0),
        Hyperparameter(
            "tolerance", "float", 0.0001, minimum=0.0000001, maximum=0.01
        ),
        Hyperparameter(
            "max_iterations", "int", 1000, minimum=50, maximum=100000
        ),
    )

    def __init__(self) -> None:
        super().__init__()
        self.arrays: dict[str, np.ndarray] = {}
        self.classifier: LogregClassifier | None = None
        self.solver = None  # the fitted scikit-learn model, kept for tests
        self.training_metrics: dict[str, float] = {}

    def fit(
        self,
        features: np.ndarray,
        labels: np.ndarray,
        hyperparameters: dict[str, Any],
        seed: int,
    ) -> None:
        # Imported when a model is fitted, not at startup.
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.linear_model import LogisticRegression

        if len(self.labels) < 2:
            raise ValueError("a logistic regression needs at least two labels")
        means = features.mean(axis=0)
        deviations = features.std(axis=0)
        deviations[deviations < MIN_DEVIATION] = 1.0
        scaled = (features - means) / deviations

        index = {label: number for number, label in enumerate(self.labels)}
        targets = np.array([index[label] for label in labels], dtype=int)

        self.solver = LogisticRegression(
            **calibration_penalty(LogisticRegression, hyperparameters["c"]),
            tol=hyperparameters["tolerance"],
            max_iter=hyperparameters["max_iterations"],
        )
        with warnings.catch_warnings():
            # The iteration limit is reported by a metric instead.
            warnings.simplefilter("ignore", ConvergenceWarning)
            self.solver.fit(scaled, targets)
        if list(self.solver.classes_) != list(range(len(self.labels))):
            raise ValueError("every label needs gestures in the training set")

        if len(self.labels) == 2:
            weights = np.column_stack(
                [np.zeros(scaled.shape[1]), self.solver.coef_[0]]
            )
            biases = np.array([0.0, self.solver.intercept_[0]])
        else:
            weights = self.solver.coef_.T
            biases = self.solver.intercept_

        self.arrays = {
            "means": means,
            "deviations": deviations,
            "weights": np.ascontiguousarray(weights, dtype=float),
            "biases": np.asarray(biases, dtype=float),
        }
        self.classifier = LogregClassifier(
            self.arrays, self.labels, normalize.DEFAULT_POINTS
        )
        iterations = int(np.max(self.solver.n_iter_))
        self.training_metrics = {
            "iterations_run": float(iterations),
            "iteration_limit_hits": float(
                iterations >= hyperparameters["max_iterations"]
            ),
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
