import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.normalize import output_size
from wand_core.testing.datasets import write_synthetic_dataset
from wand_train import cli
from wand_train.data import builder, gestureset
from wand_train.trainers.base import HyperparameterError
from wand_train.trainers.builtin import register_builtin_families
from wand_train.trainers.fake import (
    register_fake_family,
    unregister_fake_family,
)
from wand_train.trainers.mlp import MlpTrainer, split_stopping_set
from wand_train.trainers.registry import (
    UnknownFamilyError,
    get_trainer,
    trainer_families,
)

SIZE = output_size(64)
SMALL = {"hidden_layers": 1, "hidden_units": 16, "max_epochs": 60}


@pytest.fixture(scope="module")
def sets(tmp_path_factory):
    root = tmp_path_factory.mktemp("mlp")
    write_synthetic_dataset(
        root / "data" / "ann", authors=("ann", "bob"), samples_per_shape=12
    )
    builder.build([root / "data" / "ann"], root / "td", root=root)
    return gestureset.load(root / "td").train_test_split(seed=1)


def random_problem(count=60, labels=("a", "b", "c"), seed=0):
    """Features and labels with no relation between them."""
    rng = np.random.default_rng(seed)
    features = rng.normal(size=(count, SIZE))
    names = np.array([labels[number % len(labels)] for number in range(count)])
    return features, names


# --- Hyperparameters -----------------------------------------------------


def test_defaults_fill_in():
    values = MlpTrainer().validate({})
    assert values == {
        "hidden_layers": 2,
        "hidden_units": 128,
        "activation": "relu",
        "dropout": 0.1,
        "learning_rate": 0.001,
        "weight_decay": 0.0001,
        "batch_size": 64,
        "max_epochs": 200,
        "patience": 15,
    }


@pytest.mark.parametrize(
    ("given", "name"),
    [
        ({"hidden_layer": 2}, "hidden_layer"),  # unknown name
        ({"hidden_layers": 2.5}, "hidden_layers"),  # wrong kind
        ({"dropout": "high"}, "dropout"),  # wrong kind
        ({"activation": "sigmoid"}, "activation"),  # not a choice
        ({"hidden_layers": 0}, "hidden_layers"),  # below range
        ({"hidden_layers": 7}, "hidden_layers"),
        ({"hidden_units": 3}, "hidden_units"),
        ({"dropout": 0.9}, "dropout"),
        ({"learning_rate": 0.0}, "learning_rate"),
        ({"weight_decay": -1.0}, "weight_decay"),
        ({"batch_size": 7}, "batch_size"),
        ({"max_epochs": 0}, "max_epochs"),
        ({"patience": 201}, "patience"),
    ],
)
def test_invalid_hyperparameters_name_the_hyperparameter(given, name):
    with pytest.raises(HyperparameterError, match=name):
        MlpTrainer().validate(given)


# --- Scaling and the stopping set ----------------------------------------


def test_scaling_comes_from_the_training_set(sets):
    training, evaluation = sets
    trainer = MlpTrainer()
    trainer.train(training, evaluation, SMALL)
    assert trainer.arrays["means"] == pytest.approx(
        training.gestures.mean(axis=0)
    )
    assert not np.allclose(
        trainer.arrays["means"], evaluation.gestures.mean(axis=0)
    )


def test_constant_input_is_saved_with_deviation_one():
    features, labels = random_problem()
    features[:, 5] = 3.0
    trainer = MlpTrainer()
    trainer.labels = ("a", "b", "c")
    trainer.fit(features, labels, trainer.validate(SMALL), seed=1)
    assert trainer.arrays["deviations"][5] == 1.0
    assert trainer.arrays["means"][5] == pytest.approx(3.0)


def test_stopping_set_is_stratified_and_disjoint():
    targets = np.array([0] * 50 + [1] * 30 + [2] * 20)
    fitting, stopping = split_stopping_set(targets, 0.10, seed=3)
    assert set(fitting).isdisjoint(stopping)
    assert sorted([*fitting, *stopping]) == list(range(100))
    assert [int((targets[stopping] == label).sum()) for label in range(3)] == [
        5,
        3,
        2,
    ]
    again = split_stopping_set(targets, 0.10, seed=3)
    assert np.array_equal(again[1], stopping)
    assert not np.array_equal(
        split_stopping_set(targets, 0.10, seed=4)[1], stopping
    )


def test_label_with_one_gesture_stays_in_the_fitting_set():
    targets = np.array([0] * 10 + [1])
    fitting, stopping = split_stopping_set(targets, 0.10, seed=0)
    assert 10 in fitting
    assert len(stopping) == 1


def test_a_training_set_without_a_pair_is_rejected():
    with pytest.raises(ValueError, match="at least two"):
        split_stopping_set(np.array([0, 1, 2]), 0.10, seed=0)


def test_stopping_set_comes_from_the_training_set_only(sets):
    training, evaluation = sets
    trainer = MlpTrainer()
    trainer.train(training, evaluation, SMALL)
    stopping = trainer.stopping_rows
    assert len(stopping) == pytest.approx(0.10 * len(training), abs=4)
    assert stopping.max() < len(training)  # row numbers of the training set
    assert set(trainer.fitting_rows).isdisjoint(stopping)
    assert len(trainer.fitting_rows) + len(stopping) == len(training)
    shares = {
        label: (training.labels[stopping] == label).mean()
        for label in set(training.labels)
    }
    assert min(shares.values()) > 0  # every label is in the stopping set


# --- Stopping ------------------------------------------------------------


def stopping_loss(trainer, features, labels):
    rows = trainer.stopping_rows
    probabilities = trainer.classifier.predict_probabilities(features[rows])
    index = [trainer.labels.index(label) for label in labels[rows]]
    return float(-np.mean(np.log(probabilities[range(len(rows)), index])))


def test_training_stops_after_patience_and_keeps_the_best_epoch():
    features, labels = random_problem(count=90)  # nothing to learn
    trainer = MlpTrainer()
    trainer.labels = ("a", "b", "c")
    values = trainer.validate(
        {**SMALL, "max_epochs": 500, "patience": 3, "learning_rate": 0.01}
    )
    trainer.fit(features, labels, values, seed=2)
    metrics = trainer.training_metrics
    assert metrics["epochs_run"] < 500
    assert metrics["epochs_run"] - metrics["best_epoch"] == 3
    # The saved weights are the best epoch's, not the last epoch's.
    assert stopping_loss(trainer, features, labels) == pytest.approx(
        metrics["stopping_log_loss"], abs=1e-4
    )


def test_max_epochs_ends_training():
    features, labels = random_problem()
    trainer = MlpTrainer()
    trainer.labels = ("a", "b", "c")
    values = trainer.validate({**SMALL, "max_epochs": 2, "patience": 50})
    trainer.fit(features, labels, values, seed=1)
    assert trainer.training_metrics["epochs_run"] == 2


# --- Learning, reproducibility, metrics ----------------------------------


def test_the_network_learns_distinct_shapes(sets):
    training, evaluation = sets
    result = MlpTrainer().train(training, evaluation, SMALL)
    chance = 1 / len(result.labels)
    assert result.metrics["accuracy"] > 0.9
    assert result.metrics["accuracy"] > chance + 0.3
    for name in (
        "accuracy",
        "macro_f1",
        "log_loss",
        "time_per_gesture_ms",
        "train_seconds",
        "epochs_run",
        "best_epoch",
        "stopping_log_loss",
        "parameter_count",
    ):
        assert name in result.metrics


def test_same_seed_gives_identical_weights(sets):
    training, evaluation = sets
    first, second, other = MlpTrainer(), MlpTrainer(), MlpTrainer()
    first.train(training, evaluation, SMALL, seed=5)
    second.train(training, evaluation, SMALL, seed=5)
    other.train(training, evaluation, SMALL, seed=6)
    for name in ("weights0", "biases0", "weights1", "biases1"):
        assert np.array_equal(first.arrays[name], second.arrays[name])
    assert not np.array_equal(
        first.arrays["weights0"], other.arrays["weights0"]
    )


def test_parameter_count_matches_the_hand_computed_count(sets):
    training, evaluation = sets
    result = MlpTrainer().train(
        training,
        evaluation,
        {"hidden_layers": 2, "hidden_units": 4, "max_epochs": 2},
    )
    labels = len(result.labels)
    expected = (SIZE * 4 + 4) + (4 * 4 + 4) + (4 * labels + labels)
    assert result.metrics["parameter_count"] == expected


def test_predictions_are_returned_on_request(sets):
    training, evaluation = sets
    result = MlpTrainer().train(
        training, evaluation, SMALL, with_predictions=True
    )
    assert len(result.predictions) == len(evaluation)
    first = result.predictions[0]
    assert first.probabilities.sum() == pytest.approx(1.0)
    assert first.confidence == pytest.approx(first.probabilities.max())


# --- Saved model ---------------------------------------------------------


def test_saved_model_loads_without_torch_and_predicts_the_same(
    sets, tmp_path, monkeypatch
):
    training, evaluation = sets
    trainer = MlpTrainer()
    trainer.train(training, evaluation, {**SMALL, "activation": "tanh"})
    folder = trainer.save(tmp_path / "model")
    expected = trainer.predict_probabilities(evaluation.gestures)

    with np.load(folder / "model.npz", allow_pickle=False) as data:
        assert "means" in data.files

    monkeypatch.setitem(sys.modules, "torch", None)
    loaded = classifiers.load(folder)
    assert loaded.labels == trainer.labels
    probabilities = loaded.predict_probabilities(evaluation.gestures)
    assert probabilities == pytest.approx(expected, abs=1e-5)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)
    assert loaded.info["hyperparameters"]["activation"] == "tanh"


# --- Registration --------------------------------------------------------


def test_main_registers_the_real_families():
    cli.main([])  # prints the help
    assert "mlp" in trainer_families()
    assert isinstance(get_trainer("mlp"), MlpTrainer)
    with pytest.raises(UnknownFamilyError):
        get_trainer("no-such-family")


def test_fake_family_helpers_work_beside_the_real_ones():
    register_builtin_families()
    register_fake_family()
    assert {"fake", "mlp"} <= set(trainer_families())
    unregister_fake_family()
    assert "fake" not in trainer_families()
    assert "mlp" in trainer_families()
