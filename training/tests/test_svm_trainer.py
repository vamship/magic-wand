import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.normalize import output_size
from wand_core.testing.datasets import write_synthetic_dataset
from wand_train import cli
from wand_train.data import builder, gestureset
from wand_train.trainers import metrics
from wand_train.trainers.base import HyperparameterError
from wand_train.trainers.builtin import register_builtin_families
from wand_train.trainers.fake import (
    register_fake_family,
    unregister_fake_family,
)
from wand_train.trainers.registry import (
    UnknownFamilyError,
    get_trainer,
    trainer_families,
)
from wand_train.trainers.svm import (
    SvmTrainer,
    calibration_fold_count,
    calibration_penalty,
)

SIZE = output_size(64)
ARRAY_NAMES = (
    "means",
    "deviations",
    "supportVectors",
    "supportCounts",
    "dualCoefficients",
    "intercepts",
    "kernel",
    "gamma",
    "coef0",
    "degree",
    "calibrationWeights",
    "calibrationBiases",
)


@pytest.fixture(scope="module")
def sets(tmp_path_factory):
    root = tmp_path_factory.mktemp("svm")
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


def fitted(features, labels, values=None, seed=1):
    trainer = SvmTrainer()
    trainer.labels = tuple(sorted(set(labels)))
    trainer.fit(features, labels, trainer.validate(values), seed)
    return trainer


# --- Hyperparameters -----------------------------------------------------


def test_defaults_fill_in():
    assert SvmTrainer().validate({}) == {
        "kernel": "rbf",
        "c": 10.0,
        "gamma": 0.005,
        "degree": 3,
        "coef0": 1.0,
        "tolerance": 0.001,
        "max_iterations": 1000000,
        "calibration_c": 1.0,
        "calibration_folds": 5,
    }


@pytest.mark.parametrize(
    ("given", "name"),
    [
        ({"C": 1.0}, "C"),  # unknown name
        ({"gama": 0.1}, "gama"),  # unknown name
        ({"gamma": "scale"}, "gamma"),  # wrong kind
        ({"degree": 2.5}, "degree"),  # wrong kind
        ({"kernel": "sigmoid"}, "kernel"),  # not a choice
        ({"c": 0.0}, "'c'"),  # below range
        ({"c": 1001.0}, "'c'"),
        ({"gamma": 11.0}, "gamma"),
        ({"degree": 1}, "degree"),
        ({"degree": 6}, "degree"),
        ({"coef0": -1.0}, "coef0"),
        ({"tolerance": 0.5}, "tolerance"),
        ({"max_iterations": 999}, "max_iterations"),
        ({"calibration_c": 0.0}, "calibration_c"),
        ({"calibration_folds": 1}, "calibration_folds"),
        ({"calibration_folds": 11}, "calibration_folds"),
    ],
)
def test_invalid_hyperparameters_name_the_hyperparameter(given, name):
    with pytest.raises(HyperparameterError, match=name):
        SvmTrainer().validate(given)


# --- Scaling and calibration ---------------------------------------------


def test_scaling_comes_from_the_training_set(sets):
    training, evaluation = sets
    shifted = evaluation.gestures + 100.0  # very different values
    trainer = SvmTrainer()
    trainer.train(training, evaluation)
    assert trainer.arrays["means"] == pytest.approx(
        training.gestures.mean(axis=0)
    )
    assert not np.allclose(trainer.arrays["means"], shifted.mean(axis=0))


def test_constant_input_is_saved_with_deviation_one():
    features, labels = random_problem()
    features[:, 5] = 3.0
    trainer = fitted(features, labels)
    assert trainer.arrays["deviations"][5] == 1.0
    assert trainer.arrays["means"][5] == pytest.approx(3.0)


def test_calibration_folds_are_stratified_and_cover_every_row():
    features, labels = random_problem(count=63)  # 21 per label
    trainer = fitted(features, labels, {"calibration_folds": 5})
    folds = trainer.calibration_fold_of_row
    assert len(folds) == len(features)
    assert sorted(set(folds)) == [0, 1, 2, 3, 4]
    for label in ("a", "b", "c"):
        counts = np.bincount(folds[labels == label], minlength=5)
        assert counts.max() - counts.min() <= 1


def test_fold_count_follows_the_rarest_label():
    assert calibration_fold_count(np.array([0] * 10 + [1] * 3), 5) == 3
    assert calibration_fold_count(np.array([0] * 10 + [1] * 10), 5) == 5
    features, labels = random_problem(count=9)  # 3 per label
    trainer = fitted(features, labels, {"calibration_folds": 5})
    assert sorted(set(trainer.calibration_fold_of_row)) == [0, 1, 2]


def test_a_label_with_one_gesture_is_rejected():
    features, labels = random_problem(count=10)
    labels[-1] = "lonely"
    with pytest.raises(ValueError, match="at least two gestures"):
        fitted(features, labels)


def test_the_evaluation_set_takes_no_part_in_training(sets):
    training, evaluation = sets
    half = len(evaluation) // 2
    first, second = evaluation.split([0.5, 0.5], seed=3)
    assert len(first) and len(second) and half
    one, other = SvmTrainer(), SvmTrainer()
    one.train(training, first)
    other.train(training, second)
    for name in ARRAY_NAMES:
        assert np.array_equal(one.arrays[name], other.arrays[name])


# --- Learning, decision values, reproducibility --------------------------


@pytest.mark.parametrize("kernel", ["rbf", "poly", "linear"])
def test_the_svm_learns_distinct_shapes(sets, kernel):
    training, evaluation = sets
    result = SvmTrainer().train(training, evaluation, {"kernel": kernel})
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
        "support_vector_count",
        "calibration_log_loss",
        "iteration_limit_hits",
    ):
        assert name in result.metrics
    assert result.metrics["iteration_limit_hits"] == 0


@pytest.mark.parametrize("labels", [("a", "b"), ("a", "b", "c", "d")])
@pytest.mark.parametrize("kernel", ["rbf", "poly", "linear"])
def test_decision_values_equal_the_solvers(labels, kernel):
    features, names = random_problem(count=48, labels=labels, seed=4)
    features[names == labels[0], 0] += 2.0  # something to learn
    trainer = fitted(features, names, {"kernel": kernel, "gamma": 0.01})
    scaled = (features - trainer.arrays["means"]) / trainer.arrays["deviations"]
    expected = trainer.solver.decision_function(scaled).reshape(
        len(features), -1
    )
    assert trainer.classifier.decision_values(features) == pytest.approx(
        expected, abs=1e-8
    )


def test_two_labels_give_probabilities_that_sum_to_one():
    features, labels = random_problem(count=40, labels=("a", "b"))
    trainer = fitted(features, labels)
    probabilities = trainer.predict_probabilities(features)
    assert probabilities.shape == (40, 2)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)
    assert trainer.arrays["calibrationWeights"].shape == (1, 2)


def test_same_seed_gives_identical_arrays(sets):
    training, evaluation = sets
    first, second = SvmTrainer(), SvmTrainer()
    first.train(training, evaluation, seed=5)
    second.train(training, evaluation, seed=5)
    for name in ARRAY_NAMES:
        assert np.array_equal(first.arrays[name], second.arrays[name])


# --- Metrics -------------------------------------------------------------


def test_macro_precision_and_recall_match_hand_computation():
    true = ["a", "a", "a", "b", "b", "c"]
    predicted = ["a", "a", "b", "b", "a", "a"]  # "c" is never predicted
    # precision: a 2/4, b 1/2, c 0 (never predicted)
    assert metrics.macro_precision(true, predicted) == pytest.approx(
        (2 / 4 + 1 / 2 + 0) / 3
    )
    # recall: a 2/3, b 1/2, c 0/1
    assert metrics.macro_recall(true, predicted) == pytest.approx(
        (2 / 3 + 1 / 2 + 0) / 3
    )


def test_support_vector_count_matches_the_saved_vectors(sets):
    training, evaluation = sets
    trainer = SvmTrainer()
    result = trainer.train(training, evaluation)
    assert result.metrics["support_vector_count"] == len(
        trainer.arrays["supportVectors"]
    )


def test_iteration_limit_hits_are_counted():
    features, labels = random_problem()
    trainer = SvmTrainer()
    trainer.labels = ("a", "b", "c")
    values = {**trainer.validate({}), "max_iterations": 1}
    trainer.fit(features, labels, values, seed=1)
    assert trainer.training_metrics["iteration_limit_hits"] >= 1


# --- Saved model ---------------------------------------------------------


def test_saved_model_loads_without_sklearn_and_predicts_the_same(
    sets, tmp_path, monkeypatch
):
    training, evaluation = sets
    trainer = SvmTrainer()
    trainer.train(training, evaluation, {"kernel": "poly"})
    folder = trainer.save(tmp_path / "model")
    expected = trainer.predict_probabilities(evaluation.gestures)

    with np.load(folder / "model.npz", allow_pickle=False) as data:
        assert set(data.files) == set(ARRAY_NAMES)

    monkeypatch.setitem(sys.modules, "sklearn", None)
    loaded = classifiers.load(folder)
    assert loaded.labels == trainer.labels
    probabilities = loaded.predict_probabilities(evaluation.gestures)
    assert probabilities == pytest.approx(expected, abs=1e-5)
    assert probabilities.sum(axis=1) == pytest.approx(1.0)
    assert loaded.info["hyperparameters"]["kernel"] == "poly"
    assert loaded.info["hyperparameters"]["calibration_c"] == 1.0


# --- Registration --------------------------------------------------------


def test_main_registers_the_svm_family():
    cli.main([])  # prints the help
    assert {"mlp", "svm"} <= set(trainer_families())
    assert isinstance(get_trainer("svm"), SvmTrainer)
    with pytest.raises(UnknownFamilyError):
        get_trainer("no-such-family")


def test_fake_family_helpers_work_beside_the_svm():
    register_builtin_families()
    register_fake_family()
    assert {"fake", "mlp", "svm"} <= set(trainer_families())
    unregister_fake_family()
    assert "fake" not in trainer_families()
    assert "svm" in trainer_families()


def test_calibration_penalty_follows_the_installed_version():
    class Old:
        def __init__(self, C=1.0):  # noqa: N803 (as scikit-learn)
            pass

    class New:
        def __init__(self, C=1.0, alpha=None):  # noqa: N803
            pass

    assert calibration_penalty(Old, 4.0) == {"C": 4.0}
    assert calibration_penalty(New, 4.0) == {"alpha": 0.25}
