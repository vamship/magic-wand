import json
import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.classifiers import InvalidClassifierFileError, LogregClassifier
from wand_core.normalize import output_size

LABELS = ["alohomora", "reparo", "silencio"]
SIZE = output_size(64)


def small_arrays(labels=3, seed=0):
    """Random arrays of a logistic regression."""
    rng = np.random.default_rng(seed)
    return {
        "means": rng.normal(size=SIZE),
        "deviations": rng.uniform(0.5, 2.0, size=SIZE),
        "weights": rng.normal(size=(SIZE, labels)) * 0.1,
        "biases": rng.normal(size=labels),
    }


def write_folder(folder, arrays, labels=LABELS, **changes):
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "formatVersion": 1,
        "family": "logreg",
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


def softmax(scores):
    scores = np.asarray(scores, dtype=float)
    exponentials = np.exp(scores - scores.max())
    return exponentials / exponentials.sum()


def hand_model(labels=3):
    """Weights on the first two inputs only, with a scaled first input."""
    weights = np.zeros((SIZE, labels))
    weights[0, :] = [1.0, -1.0, 0.5][:labels]
    weights[1, :] = [0.0, 2.0, -1.0][:labels]
    means = np.zeros(SIZE)
    means[0] = 1.0
    deviations = np.ones(SIZE)
    deviations[0] = 2.0
    return {
        "means": means,
        "deviations": deviations,
        "weights": weights,
        "biases": np.array([0.1, -0.2, 0.3][:labels]),
    }


def test_probabilities_match_hand_computation():
    classifier = LogregClassifier(hand_model(), LABELS, 64)
    # The first input (2 - 1) / 2 = 0.5 after scaling, the second -1.
    scores = [
        1.0 * 0.5 + 0.0 * -1.0 + 0.1,
        -1.0 * 0.5 + 2.0 * -1.0 - 0.2,
        0.5 * 0.5 - 1.0 * -1.0 + 0.3,
    ]
    prediction = classifier.predict(unit(2.0, -1.0))
    assert classifier.scores(unit(2.0, -1.0)[None, :])[0] == pytest.approx(
        scores
    )
    assert prediction.probabilities == pytest.approx(softmax(scores))
    assert prediction.label == LABELS[int(np.argmax(scores))]
    assert prediction.confidence == pytest.approx(max(softmax(scores)))


def test_two_labels_match_hand_computation():
    classifier = LogregClassifier(hand_model(2), LABELS[:2], 64)
    scores = [0.5 + 0.1, -0.5 - 2.0 - 0.2]
    assert classifier.predict(unit(2.0, -1.0)).probabilities == pytest.approx(
        softmax(scores)
    )


def test_large_scores_do_not_overflow():
    arrays = small_arrays()
    arrays["biases"] = np.array([1e4, -1e4, 0.0])
    classifier = LogregClassifier(arrays, LABELS, 64)
    probabilities = classifier.predict_probabilities(np.zeros((2, SIZE)))
    assert np.all(np.isfinite(probabilities))
    assert probabilities.sum(axis=1) == pytest.approx([1.0, 1.0], abs=1e-6)
    assert classifier.predict(np.zeros(SIZE)).label == LABELS[0]


def test_batch_and_single_agree():
    classifier = LogregClassifier(small_arrays(), LABELS, 64)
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
    assert "logreg" in classifiers.registered_families()
    loaded = classifiers.load(folder)
    direct = LogregClassifier(arrays, LABELS, 64)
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
        (drop("weights"), "weights"),
        (drop("biases"), "biases"),
        (replace("means", np.zeros(SIZE - 1)), "means"),
        (replace("deviations", np.zeros(SIZE + 1)), "deviations"),
        (replace("deviations", np.zeros(SIZE)), "zero"),
        (replace("weights", np.zeros((SIZE, 2))), "weights"),
        (replace("weights", np.zeros(SIZE)), "weights"),
        (replace("biases", np.zeros(2)), "biases"),
        (replace("biases", np.array(["a", "b", "c"])), "number"),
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
    arrays["weights"] = np.array([object()] * 3, dtype=object)
    np.savez(folder / "model.npz", **arrays)  # pickles the object array
    with pytest.raises(InvalidClassifierFileError):
        classifiers.load(folder)
