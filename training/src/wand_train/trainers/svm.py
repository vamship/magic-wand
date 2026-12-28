"""The SVM trainer (``training/docs/family-svm.md``).

Pairwise (one-versus-one) kernel SVMs trained with scikit-learn, and a
multinomial logistic calibration fitted on out-of-fold decision values of the
training set. The model is saved as plain arrays that the library's numpy
classifier evaluates.
"""

from __future__ import annotations

import inspect
import warnings
from pathlib import Path
from typing import Any

import numpy as np

from wand_core import normalize
from wand_core.classifiers.svm import MODEL_FILE, SvmClassifier
from wand_train.trainers import metrics
from wand_train.trainers.base import Hyperparameter, Trainer

FAMILY = "svm"
MIN_DEVIATION = 1e-12
CALIBRATION_MAX_ITERATIONS = 1000
CACHE_MB = 500


def calibration_fold_count(targets: np.ndarray, requested: int) -> int:
    """The smaller of ``requested`` and the rarest label's gesture count."""
    rarest = int(np.bincount(targets).min())
    if rarest < 2:
        raise ValueError(
            "every label needs at least two gestures to calibrate an SVM"
        )
    return min(requested, rarest)


def calibration_penalty(model_class, inverse_strength: float) -> dict:
    """The L2 penalty of ``C = inverse_strength`` as the model accepts it.

    scikit-learn 1.10 deprecates ``C`` in favour of ``alpha = 1 / C``, which
    gives the same results; older versions (the only ones for Python 3.11)
    know only ``C``.
    """
    if "alpha" in inspect.signature(model_class).parameters:
        return {"alpha": 1.0 / inverse_strength}
    return {"C": inverse_strength}


class SvmTrainer(Trainer):
    family = FAMILY
    hyperparameter_specs = (
        Hyperparameter(
            "kernel", "choice", "rbf", choices=("rbf", "poly", "linear")
        ),
        Hyperparameter("c", "float", 10.0, minimum=0.001, maximum=1000.0),
        Hyperparameter("gamma", "float", 0.005, minimum=0.00001, maximum=10.0),
        Hyperparameter("degree", "int", 3, minimum=2, maximum=5),
        Hyperparameter("coef0", "float", 1.0, minimum=0.0, maximum=10.0),
        Hyperparameter(
            "tolerance", "float", 0.001, minimum=0.00001, maximum=0.1
        ),
        Hyperparameter(
            "max_iterations", "int", 1000000, minimum=1000, maximum=10000000
        ),
        Hyperparameter(
            "calibration_c", "float", 1.0, minimum=0.001, maximum=1000.0
        ),
        Hyperparameter("calibration_folds", "int", 5, minimum=2, maximum=10),
    )

    def __init__(self) -> None:
        super().__init__()
        self.arrays: dict[str, np.ndarray] = {}
        self.classifier: SvmClassifier | None = None
        self.solver = None  # the final scikit-learn SVC, kept for tests
        self.calibration_fold_of_row = np.array([], dtype=int)
        self.training_metrics: dict[str, float] = {}

    def fit(
        self,
        features: np.ndarray,
        labels: np.ndarray,
        hyperparameters: dict[str, Any],
        seed: int,
    ) -> None:
        # Imported when a model is fitted, not at startup.
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import StratifiedKFold

        means = features.mean(axis=0)
        deviations = features.std(axis=0)
        deviations[deviations < MIN_DEVIATION] = 1.0
        scaled = (features - means) / deviations

        index = {label: number for number, label in enumerate(self.labels)}
        targets = np.array([index[label] for label in labels], dtype=int)
        if len(self.labels) < 2:
            raise ValueError("an SVM needs at least two labels")
        folds = calibration_fold_count(
            targets, hyperparameters["calibration_folds"]
        )

        pairs = len(self.labels) * (len(self.labels) - 1) // 2
        out_of_fold = np.zeros((len(scaled), pairs))
        self.calibration_fold_of_row = np.full(len(scaled), -1, dtype=int)
        limit_hits = 0
        splitter = StratifiedKFold(
            n_splits=folds, shuffle=True, random_state=seed
        )
        for fold, (fitting, held_out) in enumerate(
            splitter.split(scaled, targets)
        ):
            solver = self._fit_solver(
                scaled[fitting], targets[fitting], hyperparameters
            )
            limit_hits += int(solver.fit_status_ != 0)
            out_of_fold[held_out] = self._decisions(solver, scaled[held_out])
            self.calibration_fold_of_row[held_out] = fold

        calibration = LogisticRegression(
            **calibration_penalty(
                LogisticRegression, hyperparameters["calibration_c"]
            ),
            max_iter=CALIBRATION_MAX_ITERATIONS,
        )
        calibration.fit(out_of_fold, targets)
        if list(calibration.classes_) != list(range(len(self.labels))):
            raise RuntimeError("the calibration lost a label")
        calibration_log_loss = metrics.log_loss(
            labels, calibration.predict_proba(out_of_fold), self.labels
        )
        if len(self.labels) == 2:
            weights = np.column_stack([np.zeros(pairs), calibration.coef_[0]])
            biases = np.array([0.0, calibration.intercept_[0]])
        else:
            weights = calibration.coef_.T
            biases = calibration.intercept_

        self.solver = self._fit_solver(scaled, targets, hyperparameters)
        limit_hits += int(self.solver.fit_status_ != 0)

        self.arrays = {
            "means": means,
            "deviations": deviations,
            "supportVectors": np.asarray(
                self.solver.support_vectors_, dtype=float
            ),
            "supportCounts": np.asarray(self.solver.n_support_, dtype=int),
            "dualCoefficients": np.asarray(self.solver.dual_coef_, dtype=float),
            "intercepts": np.asarray(self.solver.intercept_, dtype=float),
            "kernel": np.array(hyperparameters["kernel"]),
            "gamma": np.array(float(hyperparameters["gamma"])),
            "coef0": np.array(float(hyperparameters["coef0"])),
            "degree": np.array(int(hyperparameters["degree"])),
            "calibrationWeights": np.ascontiguousarray(weights, dtype=float),
            "calibrationBiases": np.asarray(biases, dtype=float),
        }
        self.classifier = SvmClassifier(
            self.arrays, self.labels, normalize.DEFAULT_POINTS
        )
        self.training_metrics = {
            "support_vector_count": float(len(self.solver.support_vectors_)),
            "calibration_log_loss": calibration_log_loss,
            "iteration_limit_hits": float(limit_hits),
        }

    @staticmethod
    def _fit_solver(features, targets, values):
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.svm import SVC

        solver = SVC(
            kernel=values["kernel"],
            C=values["c"],
            gamma=values["gamma"],
            degree=values["degree"],
            coef0=values["coef0"],
            tol=values["tolerance"],
            max_iter=values["max_iterations"],
            decision_function_shape="ovo",
            cache_size=CACHE_MB,
        )
        with warnings.catch_warnings():
            # The iteration limit is reported by a metric instead.
            warnings.simplefilter("ignore", ConvergenceWarning)
            solver.fit(features, targets)
        return solver

    @staticmethod
    def _decisions(solver, features) -> np.ndarray:
        values = solver.decision_function(features)
        return values.reshape(len(features), -1)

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
