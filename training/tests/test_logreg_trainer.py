import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.normalize import output_size
from wand_core.testing.datasets import write_synthetic_dataset
from wand_train import cli
from wand_train.data import builder, gestureset
from wand_train.trainers.base import HyperparameterError
from wand_train.trainers.logreg import LogregTrainer
from wand_train.trainers.registry import get_trainer, trainer_families

SIZE = output_size(64)
ARRAY_NAMES = ("means", "deviations", "weights", "biases")


@pytest.fixture(scope="module")
def sets(tmp_path_factory):
    root = tmp_path_factory.mktemp("logreg")
    write_synthetic_dataset(
        root / "data" / "ann", authors=("ann", "bob"), samples_per_shape=12
    )
    builder.build([root / "data" / "ann"], root / "td", root=root)
    return gestureset.load(root / "td").train_test_split(seed=1)


def random_problem(count=60, labels=("a", "b", "c"), seed=0):
    """Features and labels with a little relation between them."""
    rng = np.random.default_rng(seed)
    features = rng.normal(size=(count, SIZE))
    names = np.array([labels[number % len(labels)] for number in range(count)])
    for number, label in enumerate(labels):
        features[names == label, number] += 2.0
    return features, names


def fitted(features, labels, values=None, seed=1):
    trainer = LogregTrainer()
    trainer.labels = tuple(sorted(set(labels)))
    trainer.fit(features, labels, trainer.validate(values), seed)
    return trainer


# --- Hyperparameters -----------------------------------------------------


def test_defaults_fill_in():
    assert LogregTrainer().validate({}) == {
        "c": 1.0,
        "tolerance": 0.0001,
        "max_iterations": 1000,
    }


@pytest.mark.parametrize(
    ("given", "name"),
    [
        ({"C": 1.0}, "C"),  # unknown name
        ({"penalty": "l1"}, "penalty"),  # unknown name
        ({"c": "big"}, "'c'"),  # wrong kind
        ({"max_iterations": 100.5}, "max_iterations"),  # wrong kind
        ({"c": 0.00001}, "'c'"),  # below range
        ({"c": 1001.0}, "'c'"),  # above range
        ({"tolerance": 0.0}, "tolerance"),
        ({"tolerance": 0.1}, "tolerance"),
        ({"max_iterations": 49}, "max_iterations"),
        ({"max_iterations": 100001}, "max_iterations"),
    ],
)
def test_invalid_hyperparameters_name_the_hyperparameter(given, name):
    with pytest.raises(HyperparameterError, match=name):
        LogregTrainer().validate(given)


# --- Scaling -------------------------------------------------------------


def test_scaling_comes_from_the_training_set(sets):
    training, evaluation = sets
    trainer = LogregTrainer()
    trainer.train(training, evaluation)
    assert trainer.arrays["means"] == pytest.approx(
        training.gestures.mean(axis=0)
    )
    assert not np.allclose(
        trainer.arrays["means"], (evaluation.gestures + 100.0).mean(axis=0)
    )


def test_constant_input_is_saved_with_deviation_one():
    features, labels = random_problem()
    features[:, 5] = 3.0
    trainer = fitted(features, labels)
    assert trainer.arrays["deviations"][5] == 1.0
    assert trainer.arrays["means"][5] == pytest.approx(3.0)


# --- Learning ------------------------------------------------------------


def test_the_model_learns_distinct_shapes(sets):
    training, evaluation = sets
    result = LogregTrainer().train(training, evaluation)
    chance = 1 / len(result.labels)
    assert result.metrics["accuracy"] > 0.9
    assert result.metrics["accuracy"] > chance + 0.3
    for name in (
        "accuracy",
        "macro_f1",
        "log_loss",
        "time_per_gesture_ms",
        "train_seconds",
        "macro_precision",
        "macro_recall",
        "iterations_run",
        "iteration_limit_hits",
    ):
        assert name in result.metrics
    assert result.metrics["iteration_limit_hits"] == 0
    assert result.metrics["iterations_run"] >= 1


@pytest.mark.parametrize("labels", [("a", "b"), ("a", "b", "c", "d")])
def test_probabilities_equal_the_solvers(labels):
    features, names = random_problem(count=48, labels=labels, seed=4)
    trainer = fitted(features, names, {"c": 0.5})
    scaled = (features - trainer.arrays["means"]) / trainer.arrays["deviations"]
    expected = trainer.solver.predict_proba(scaled)
    probabilities = trainer.predict_probabilities(features)
    assert probabilities.shape == (len(features), len(labels))
    assert probabilities == pytest.approx(expected, abs=1e-6)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)


def test_two_runs_give_identical_arrays(sets):
    training, evaluation = sets
    first, second = LogregTrainer(), LogregTrainer()
    first.train(training, evaluation, seed=5)
    second.train(training, evaluation, seed=6)
    for name in ARRAY_NAMES:
        assert np.array_equal(first.arrays[name], second.arrays[name])


def test_a_label_missing_from_the_training_set_is_an_error():
    features, labels = random_problem(labels=("a", "b"))
    trainer = LogregTrainer()
    trainer.labels = ("a", "b", "c")
    with pytest.raises(ValueError, match="every label"):
        trainer.fit(features, labels, trainer.validate({}), seed=1)


def test_iteration_limit_hits_are_counted():
    rng = np.random.default_rng(0)
    features = rng.normal(size=(200, SIZE))  # no relation to the labels
    labels = np.array(["a", "b", "c"] * 67)[:200]
    # Separable data and almost no penalty: the weights keep growing.
    trainer = fitted(
        features,
        labels,
        {"c": 1000.0, "max_iterations": 50, "tolerance": 0.0000001},
    )
    assert trainer.training_metrics["iterations_run"] == 50
    assert trainer.training_metrics["iteration_limit_hits"] == 1


# --- Saved model ---------------------------------------------------------


def test_saved_model_loads_without_sklearn_and_predicts_the_same(
    sets, tmp_path, monkeypatch
):
    training, evaluation = sets
    trainer = LogregTrainer()
    trainer.train(training, evaluation, {"c": 0.3})
    folder = trainer.save(tmp_path / "model")
    expected = trainer.predict_probabilities(evaluation.gestures)

    with np.load(folder / "model.npz", allow_pickle=False) as data:
        assert set(data.files) == set(ARRAY_NAMES)

    monkeypatch.setitem(sys.modules, "sklearn", None)
    loaded = classifiers.load(folder)
    assert loaded.labels == trainer.labels
    probabilities = loaded.predict_probabilities(evaluation.gestures)
    assert probabilities == pytest.approx(expected, abs=1e-12)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)
    assert loaded.info["hyperparameters"]["c"] == 0.3


# --- Registration --------------------------------------------------------


def test_main_registers_the_logreg_family():
    cli.main([])  # prints the help
    assert {"mlp", "svm", "logreg"} <= set(trainer_families())
    assert isinstance(get_trainer("logreg"), LogregTrainer)
