"""The MLP trainer (``training/docs/family-mlp.md``).

A fully connected network trained with PyTorch. Training stops early on a
stopping set cut from the training set, and the model is saved as plain
arrays that the library's numpy classifier evaluates.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from wand_core import normalize
from wand_core.classifiers.mlp import MODEL_FILE, MlpClassifier
from wand_train.trainers.base import Hyperparameter, Trainer

FAMILY = "mlp"
STOPPING_FRACTION = 0.10
MIN_DEVIATION = 1e-12


def split_stopping_set(
    targets: np.ndarray, fraction: float, seed: int
) -> tuple[np.ndarray, np.ndarray]:
    """Row numbers of the fitting set and of the stopping set.

    The split is stratified: a label with two or more gestures puts at least
    one in the stopping set, and a label with one stays in the fitting set.
    """
    rng = np.random.default_rng(seed)
    stopping = []
    for label in np.unique(targets):
        rows = np.flatnonzero(targets == label)
        if len(rows) < 2:
            continue
        count = min(len(rows) - 1, max(1, round(fraction * len(rows))))
        stopping.extend(rng.permutation(rows)[:count])
    stopping_rows = np.sort(np.array(stopping, dtype=int))
    if len(stopping_rows) == 0:
        raise ValueError(
            "the training set needs a label with at least two gestures"
        )
    fitting_rows = np.setdiff1d(np.arange(len(targets)), stopping_rows)
    return fitting_rows, stopping_rows


class MlpTrainer(Trainer):
    family = FAMILY
    hyperparameter_specs = (
        Hyperparameter("hidden_layers", "int", 2, minimum=1, maximum=6),
        Hyperparameter("hidden_units", "int", 128, minimum=4, maximum=1024),
        Hyperparameter(
            "activation", "choice", "relu", choices=("relu", "tanh")
        ),
        Hyperparameter("dropout", "float", 0.1, minimum=0.0, maximum=0.8),
        Hyperparameter(
            "learning_rate", "float", 0.001, minimum=0.00001, maximum=0.1
        ),
        Hyperparameter(
            "weight_decay", "float", 0.0001, minimum=0.0, maximum=0.1
        ),
        Hyperparameter("batch_size", "int", 64, minimum=8, maximum=1024),
        Hyperparameter("max_epochs", "int", 200, minimum=1, maximum=2000),
        Hyperparameter("patience", "int", 15, minimum=1, maximum=200),
    )

    def __init__(self) -> None:
        super().__init__()
        self.arrays: dict[str, np.ndarray] = {}
        self.classifier: MlpClassifier | None = None
        self.fitting_rows = np.array([], dtype=int)
        self.stopping_rows = np.array([], dtype=int)
        self.training_metrics: dict[str, float] = {}

    def fit(
        self,
        features: np.ndarray,
        labels: np.ndarray,
        hyperparameters: dict[str, Any],
        seed: int,
    ) -> None:
        import torch  # imported when a network is built, not at startup

        means = features.mean(axis=0)
        deviations = features.std(axis=0)
        deviations[deviations < MIN_DEVIATION] = 1.0
        scaled = (features - means) / deviations

        index = {label: number for number, label in enumerate(self.labels)}
        targets = np.array([index[label] for label in labels], dtype=int)
        self.fitting_rows, self.stopping_rows = split_stopping_set(
            targets, STOPPING_FRACTION, seed
        )

        previous = torch.are_deterministic_algorithms_enabled()
        torch.use_deterministic_algorithms(True)
        try:
            best = self._train_network(
                torch, scaled, targets, hyperparameters, seed
            )
        finally:
            torch.use_deterministic_algorithms(previous)

        self.arrays = {
            "means": means,
            "deviations": deviations,
            "activation": np.array(hyperparameters["activation"]),
            **best,
        }
        self.classifier = MlpClassifier(
            self.arrays, self.labels, normalize.DEFAULT_POINTS
        )

    def _train_network(self, torch, scaled, targets, values, seed) -> dict:
        torch.manual_seed(seed)
        sizes = [scaled.shape[1]]
        sizes += [values["hidden_units"]] * values["hidden_layers"]
        sizes.append(len(self.labels))
        layers = []
        for inputs, outputs in zip(sizes[:-1], sizes[1:]):
            layers.append(torch.nn.Linear(inputs, outputs))
        initialize = (
            torch.nn.init.kaiming_uniform_
            if values["activation"] == "relu"
            else torch.nn.init.xavier_uniform_
        )
        for position, layer in enumerate(layers):
            if position < len(layers) - 1:
                initialize(layer.weight)
            else:
                torch.nn.init.xavier_uniform_(layer.weight)
            torch.nn.init.zeros_(layer.bias)
        activation = (
            torch.nn.ReLU if values["activation"] == "relu" else torch.nn.Tanh
        )
        modules = []
        for layer in layers[:-1]:
            modules += [
                layer,
                activation(),
                torch.nn.Dropout(values["dropout"]),
            ]
        modules.append(layers[-1])
        network = torch.nn.Sequential(*modules)

        optimizer = torch.optim.Adam(
            network.parameters(),
            lr=values["learning_rate"],
            weight_decay=values["weight_decay"],
        )
        loss_function = torch.nn.CrossEntropyLoss()
        inputs = torch.tensor(scaled, dtype=torch.float32)
        classes = torch.tensor(targets, dtype=torch.long)
        stopping_inputs = inputs[self.stopping_rows]
        stopping_classes = classes[self.stopping_rows]
        shuffler = np.random.default_rng(seed)

        best_loss = float("inf")
        best_epoch = 0
        best_state = None
        epoch = 0
        while epoch < values["max_epochs"]:
            epoch += 1
            network.train()
            order = shuffler.permutation(self.fitting_rows)
            for start in range(0, len(order), values["batch_size"]):
                rows = torch.tensor(order[start : start + values["batch_size"]])
                optimizer.zero_grad()
                loss = loss_function(network(inputs[rows]), classes[rows])
                loss.backward()
                optimizer.step()
            network.eval()
            with torch.no_grad():
                stopping_loss = float(
                    loss_function(network(stopping_inputs), stopping_classes)
                )
            if stopping_loss < best_loss:
                best_loss, best_epoch = stopping_loss, epoch
                best_state = [
                    (
                        layer.weight.detach().numpy().T.astype(float),
                        layer.bias.detach().numpy().astype(float),
                    )
                    for layer in layers
                ]
            elif epoch - best_epoch >= values["patience"]:
                break

        self.training_metrics = {
            "epochs_run": float(epoch),
            "best_epoch": float(best_epoch),
            "stopping_log_loss": best_loss,
        }
        best = {}
        for position, (weights, biases) in enumerate(best_state):
            best[f"weights{position}"] = np.ascontiguousarray(weights)
            best[f"biases{position}"] = biases
        return best

    def predict_probabilities(self, features: np.ndarray) -> np.ndarray:
        return self.classifier.predict_probabilities(features)

    def extra_metrics(self, features, labels, probabilities) -> dict:
        count = sum(
            array.size
            for name, array in self.arrays.items()
            if name.startswith(("weights", "biases"))
        )
        return {**self.training_metrics, "parameter_count": float(count)}

    def write_model(self, folder: Path) -> None:
        np.savez(Path(folder) / MODEL_FILE, **self.arrays)
