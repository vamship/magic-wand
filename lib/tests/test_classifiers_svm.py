import json
import math
import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.classifiers import InvalidClassifierFileError, SvmClassifier
from wand_core.normalize import output_size

LABELS = ["alohomora", "reparo", "silencio"]
SIZE = output_size(64)


def small_arrays(kernel="rbf", counts=(2, 3, 1), seed=0):
    """Random arrays of a three-label SVM."""
    rng = np.random.default_rng(seed)
    support = sum(counts)
    labels = len(counts)
    pairs = labels * (labels - 1) // 2
    return {
        "means": rng.normal(size=SIZE),
        "deviations": rng.uniform(0.5, 2.0, size=SIZE),
        "supportVectors": rng.normal(size=(support, SIZE)),
        "supportCounts": np.array(counts),
        "dualCoefficients": rng.normal(size=(labels - 1, support)),
        "intercepts": rng.normal(size=pairs),
        "kernel": np.array(kernel),
        "gamma": np.array(0.01),
        "coef0": np.array(1.0),
        "degree": np.array(3),
        "calibrationWeights": rng.normal(size=(pairs, labels)),
        "calibrationBiases": rng.normal(size=labels),
    }


def write_folder(folder, arrays, labels=LABELS, **changes):
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "formatVersion": 1,
        "family": "svm",
        "labels": labels,
        "normalization": {"points": 64, "version": 1},
        "someExtraField": 1,
    }
    data.update(changes)
    (folder / "classifier.json").write_text(json.dumps(data))
    np.savez(folder / "model.npz", **arrays)
    return folder


def unit(*values):
    """A vector of the input size whose first entries are ``values``."""
    vector = np.zeros(SIZE)
    vector[: len(values)] = values
    return vector


def hand_model(kernel):
    """One support vector per label, in the first two inputs only."""
    return {
        "means": np.zeros(SIZE),
        "deviations": np.ones(SIZE),
        "supportVectors": np.stack([unit(1, 0), unit(0, 1), unit(1, 1)]),
        "supportCounts": np.array([1, 1, 1]),
        "dualCoefficients": np.array([[1.0, -0.5, 0.25], [0.75, -1.0, -0.5]]),
        "intercepts": np.array([0.1, -0.2, 0.3]),
        "kernel": np.array(kernel),
        "gamma": np.array(0.5),
        "coef0": np.array(1.0),
        "degree": np.array(2),
        "calibrationWeights": np.array(
            [[1.0, -1.0, 0.0], [1.0, 0.0, -1.0], [0.0, 1.0, -1.0]]
        ),
        "calibrationBiases": np.array([0.0, 0.1, -0.1]),
    }


def softmax(scores):
    scores = np.asarray(scores, dtype=float)
    exponentials = np.exp(scores - scores.max())
    return exponentials / exponentials.sum()


# Kernel values between the gesture (0.5, -1) and the support vectors (1, 0),
# (0, 1) and (1, 1), worked out by hand for gamma 0.5, coef0 1 and degree 2.
HAND_KERNELS = {
    # squared distances 1.25, 4.25 and 4.25
    "rbf": [math.exp(-0.625), math.exp(-2.125), math.exp(-2.125)],
    # dot products 0.5, -1 and -0.5
    "linear": [0.5, -1.0, -0.5],
    # (0.5 * dot + 1) ** 2
    "poly": [1.25**2, 0.5**2, 0.75**2],
}


@pytest.mark.parametrize("kernel", ["rbf", "poly", "linear"])
def test_probabilities_match_hand_computation(kernel):
    classifier = SvmClassifier(hand_model(kernel), LABELS, 64)
    first, second, third = HAND_KERNELS[kernel]
    decisions = [
        1.0 * first - 0.5 * second + 0.1,  # pair (0, 1)
        0.75 * first + 0.25 * third - 0.2,  # pair (0, 2)
        -1.0 * second - 0.5 * third + 0.3,  # pair (1, 2)
    ]
    scores = [
        decisions[0] + decisions[1],
        -decisions[0] + decisions[2] + 0.1,
        -decisions[1] - decisions[2] - 0.1,
    ]
    gesture = unit(0.5, -1.0)
    assert classifier.decision_values(gesture[None, :])[0] == pytest.approx(
        decisions
    )
    prediction = classifier.predict(gesture)
    assert prediction.probabilities == pytest.approx(softmax(scores))
    assert prediction.label == LABELS[int(np.argmax(scores))]
    assert prediction.confidence == pytest.approx(max(softmax(scores)))


def test_two_labels_match_hand_computation():
    arrays = {
        "means": np.zeros(SIZE),
        "deviations": np.ones(SIZE),
        "supportVectors": np.stack([unit(1, 0), unit(0, 1)]),
        "supportCounts": np.array([1, 1]),
        "dualCoefficients": np.array([[0.8, -0.6]]),
        "intercepts": np.array([0.2]),
        "kernel": np.array("linear"),
        "gamma": np.array(1.0),
        "coef0": np.array(0.0),
        "degree": np.array(3),
        "calibrationWeights": np.array([[0.0, 2.0]]),
        "calibrationBiases": np.array([0.0, -0.5]),
    }
    classifier = SvmClassifier(arrays, LABELS[:2], 64)
    gesture = unit(0.5, -1.0)
    decision = 0.8 * 0.5 - 0.6 * -1.0 + 0.2
    assert classifier.decision_values(gesture[None, :])[0] == pytest.approx(
        [decision]
    )
    assert classifier.predict(gesture).probabilities == pytest.approx(
        softmax([0.0, 2.0 * decision - 0.5])
    )


def test_scaling_is_applied_before_the_kernel():
    arrays = hand_model("linear")
    arrays["means"][0] = 1.0
    arrays["deviations"][0] = 2.0
    scaled = SvmClassifier(arrays, LABELS, 64)
    plain = SvmClassifier(hand_model("linear"), LABELS, 64)
    # (2 - 1) / 2 = 0.5 after scaling
    assert scaled.predict(unit(2.0, -1.0)).probabilities == pytest.approx(
        plain.predict(unit(0.5, -1.0)).probabilities
    )


def test_large_scores_do_not_overflow():
    arrays = small_arrays()
    arrays["calibrationBiases"] = np.array([1e4, -1e4, 0.0])
    classifier = SvmClassifier(arrays, LABELS, 64)
    probabilities = classifier.predict_probabilities(np.zeros((2, SIZE)))
    assert np.all(np.isfinite(probabilities))
    assert probabilities.sum(axis=1) == pytest.approx([1.0, 1.0], abs=1e-6)
    assert classifier.predict(np.zeros(SIZE)).label == LABELS[0]


@pytest.mark.parametrize("kernel", ["rbf", "poly", "linear"])
def test_batch_and_single_agree(kernel):
    classifier = SvmClassifier(small_arrays(kernel), LABELS, 64)
    gestures = np.random.default_rng(1).normal(size=(5, SIZE))
    batch = classifier.predict(gestures)
    for gesture, predicted in zip(gestures, batch, strict=True):
        single = classifier.predict(gesture)
        assert single.label == predicted.label
        assert single.probabilities == pytest.approx(predicted.probabilities)
        assert single.probabilities.sum() == pytest.approx(1.0, abs=1e-6)


def test_load_finds_the_family_without_registration(tmp_path):
    arrays = small_arrays()
    folder = write_folder(tmp_path / "model", arrays)
    assert "svm" in classifiers.registered_families()
    loaded = classifiers.load(folder)
    direct = SvmClassifier(arrays, LABELS, 64)
    gestures = np.random.default_rng(2).normal(size=(4, SIZE))
    assert loaded.predict_probabilities(gestures) == pytest.approx(
        direct.predict_probabilities(gestures)
    )
    assert loaded.info["some_extra_field"] == 1


def test_loading_needs_no_sklearn(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "sklearn", None)
    folder = write_folder(tmp_path / "model", small_arrays())
    prediction = classifiers.load(folder).predict(np.zeros(SIZE))
    assert prediction.probabilities.sum() == pytest.approx(1.0)


def drop(name):
    def change(arrays):
        del arrays[name]

    return change


def replace(name, value):
    def change(arrays):
        arrays[name] = value

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (drop("means"), "means"),
        (drop("deviations"), "deviations"),
        (drop("supportVectors"), "supportVectors"),
        (drop("supportCounts"), "supportCounts"),
        (drop("dualCoefficients"), "dualCoefficients"),
        (drop("intercepts"), "intercepts"),
        (drop("kernel"), "kernel"),
        (drop("gamma"), "gamma"),
        (drop("coef0"), "coef0"),
        (drop("degree"), "degree"),
        (drop("calibrationWeights"), "calibrationWeights"),
        (drop("calibrationBiases"), "calibrationBiases"),
        (replace("means", np.zeros(SIZE - 1)), "means"),
        (replace("deviations", np.zeros(SIZE)), "zero"),
        (replace("supportVectors", np.zeros((6, SIZE - 1))), "supportVectors"),
        (replace("supportVectors", np.zeros(SIZE)), "supportVectors"),
        (replace("dualCoefficients", np.zeros((2, 5))), "dualCoefficients"),
        (replace("intercepts", np.zeros(2)), "intercepts"),
        (replace("calibrationWeights", np.zeros((3, 2))), "calibrationWeig"),
        (replace("calibrationBiases", np.zeros(2)), "calibrationBiases"),
        (replace("supportCounts", np.array([3, 3])), "supportCounts"),
        (replace("supportCounts", np.array([3, 4, -1])), "at least zero"),
        (replace("supportCounts", np.array([2.5, 2.5, 1])), "integers"),
        (replace("supportCounts", np.array([2, 2, 1])), "sum to 5"),
        (replace("gamma", np.array("big")), "gamma"),
        (replace("gamma", np.array([0.1, 0.2])), "gamma"),
        (replace("gamma", np.array(0.0)), "above zero"),
        (replace("degree", np.array(0)), "degree"),
        (replace("degree", np.array(2.5)), "degree"),
        (replace("kernel", np.array("sigmoid")), "sigmoid"),
        (replace("kernel", np.array(["rbf", "rbf"])), "kernel"),
    ],
)
def test_invalid_model_is_rejected(tmp_path, change, message):
    arrays = small_arrays()
    change(arrays)
    folder = write_folder(tmp_path / "model", arrays)
    with pytest.raises(InvalidClassifierFileError, match=message):
        classifiers.load(folder)


def test_model_with_wrong_label_count_is_rejected(tmp_path):
    folder = write_folder(
        tmp_path / "model", small_arrays(), labels=LABELS + ["extra"]
    )
    with pytest.raises(InvalidClassifierFileError, match="shape"):
        classifiers.load(folder)


def test_model_with_one_label_is_rejected(tmp_path):
    folder = write_folder(tmp_path / "model", small_arrays(), labels=["one"])
    with pytest.raises(InvalidClassifierFileError, match="two labels"):
        classifiers.load(folder)


def test_missing_model_file_is_rejected(tmp_path):
    folder = write_folder(tmp_path / "model", small_arrays())
    (folder / "model.npz").unlink()
    with pytest.raises(InvalidClassifierFileError, match="model.npz"):
        classifiers.load(folder)


def test_pickled_object_arrays_are_never_loaded(tmp_path):
    folder = write_folder(tmp_path / "model", small_arrays())
    arrays = small_arrays()
    arrays["supportVectors"] = np.array([object()] * 6, dtype=object)
    np.savez(folder / "model.npz", **arrays)  # pickles the object array
    with pytest.raises(InvalidClassifierFileError):
        classifiers.load(folder)
