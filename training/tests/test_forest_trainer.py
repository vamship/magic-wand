import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.normalize import output_size
from wand_core.testing.datasets import write_synthetic_dataset
from wand_train import cli
from wand_train.data import builder, gestureset
from wand_train.trainers.base import HyperparameterError
from wand_train.trainers.forest import ForestTrainer
from wand_train.trainers.registry import get_trainer, trainer_families

SIZE = output_size(64)
ARRAY_NAMES = (
    "roots",
    "features",
    "thresholds",
    "leftChildren",
    "rightChildren",
    "shares",
)
SMALL = {"tree_count": 10}


@pytest.fixture(scope="module")
def sets(tmp_path_factory):
    root = tmp_path_factory.mktemp("forest")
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
        features[names == label, number] += 1.0
    return features, names


def fitted(features, labels, values=None, seed=1):
    trainer = ForestTrainer()
    trainer.labels = tuple(sorted(set(labels)))
    trainer.fit(features, labels, trainer.validate(values or SMALL), seed)
    return trainer


# --- Hyperparameters -----------------------------------------------------


def test_defaults_fill_in():
    assert ForestTrainer().validate({}) == {
        "tree_count": 300,
        "max_depth": 0,
        "min_samples_leaf": 1,
        "feature_fraction": 0.07,
        "criterion": "gini",
        "bootstrap": True,
    }


@pytest.mark.parametrize(
    ("given", "name"),
    [
        ({"n_estimators": 10}, "n_estimators"),  # unknown name
        ({"tree_count": 10.5}, "tree_count"),  # wrong kind
        ({"bootstrap": 1}, "bootstrap"),  # wrong kind
        ({"criterion": "log_loss"}, "criterion"),  # not a choice
        ({"tree_count": 9}, "tree_count"),  # below range
        ({"tree_count": 2001}, "tree_count"),  # above range
        ({"max_depth": -1}, "max_depth"),
        ({"max_depth": 101}, "max_depth"),
        ({"min_samples_leaf": 0}, "min_samples_leaf"),
        ({"min_samples_leaf": 51}, "min_samples_leaf"),
        ({"feature_fraction": 0.001}, "feature_fraction"),
        ({"feature_fraction": 1.5}, "feature_fraction"),
    ],
)
def test_invalid_hyperparameters_name_the_hyperparameter(given, name):
    with pytest.raises(HyperparameterError, match=name):
        ForestTrainer().validate(given)


# --- Learning ------------------------------------------------------------


def test_the_forest_learns_distinct_shapes(sets):
    training, evaluation = sets
    result = ForestTrainer().train(training, evaluation, {"tree_count": 50})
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
        "node_count",
        "mean_depth",
    ):
        assert name in result.metrics
    assert result.metrics["mean_depth"] >= 1


@pytest.mark.parametrize("labels", [("a", "b"), ("a", "b", "c", "d")])
@pytest.mark.parametrize("values", [{}, {"max_depth": 3}, {"bootstrap": False}])
def test_probabilities_equal_the_solvers(labels, values):
    features, names = random_problem(count=80, labels=labels, seed=4)
    trainer = fitted(features, names, {**SMALL, **values})
    expected = trainer.solver.predict_proba(features)
    probabilities = trainer.predict_probabilities(features)
    assert probabilities.shape == (len(features), len(labels))
    assert probabilities == pytest.approx(expected, abs=1e-9)
    # also on gestures the forest has not seen
    unseen, _ = random_problem(count=40, labels=labels, seed=9)
    assert trainer.predict_probabilities(unseen) == pytest.approx(
        trainer.solver.predict_proba(unseen), abs=1e-9
    )


def test_the_same_seed_gives_identical_arrays_and_others_differ(sets):
    training, evaluation = sets
    first, second, third = ForestTrainer(), ForestTrainer(), ForestTrainer()
    first.train(training, evaluation, SMALL, seed=5)
    second.train(training, evaluation, SMALL, seed=5)
    third.train(training, evaluation, SMALL, seed=6)
    for name in ARRAY_NAMES:
        assert np.array_equal(first.arrays[name], second.arrays[name])
    assert not all(
        np.array_equal(first.arrays[name], third.arrays[name])
        for name in ARRAY_NAMES
    )


def test_a_label_missing_from_the_training_set_is_an_error():
    features, labels = random_problem(labels=("a", "b"))
    trainer = ForestTrainer()
    trainer.labels = ("a", "b", "c")
    with pytest.raises(ValueError, match="every label"):
        trainer.fit(features, labels, trainer.validate(SMALL), seed=1)


def test_node_count_matches_the_saved_nodes(sets):
    training, evaluation = sets
    trainer = ForestTrainer()
    result = trainer.train(training, evaluation, SMALL)
    assert result.metrics["node_count"] == len(trainer.arrays["features"])
    assert result.metrics["node_count"] == sum(
        tree.tree_.node_count for tree in trainer.solver.estimators_
    )


# --- Saved model ---------------------------------------------------------


def test_saved_model_loads_without_sklearn_and_predicts_the_same(
    sets, tmp_path, monkeypatch
):
    training, evaluation = sets
    trainer = ForestTrainer()
    trainer.train(training, evaluation, {**SMALL, "criterion": "entropy"})
    folder = trainer.save(tmp_path / "model")
    expected = trainer.predict_probabilities(evaluation.gestures)

    with np.load(folder / "model.npz", allow_pickle=False) as data:
        assert set(data.files) == set(ARRAY_NAMES)
        assert data["features"].dtype == np.int32

    monkeypatch.setitem(sys.modules, "sklearn", None)
    loaded = classifiers.load(folder)
    assert loaded.labels == trainer.labels
    probabilities = loaded.predict_probabilities(evaluation.gestures)
    assert probabilities == pytest.approx(expected, abs=1e-12)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)
    assert loaded.info["hyperparameters"]["criterion"] == "entropy"


# --- Registration --------------------------------------------------------


def test_main_registers_the_forest_family():
    cli.main([])  # prints the help
    assert {"mlp", "svm", "logreg", "forest"} <= set(trainer_families())
    assert isinstance(get_trainer("forest"), ForestTrainer)
