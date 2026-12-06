import json
import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.classifiers import (
    InvalidClassifierFileError,
    MlpClassifier,
)
from wand_core.normalize import output_size

LABELS = ["alohomora", "reparo", "silencio"]
SIZE = output_size(64)


def small_arrays(activation="relu", hidden=(4, 3), seed=0):
    """Random arrays of a network with two hidden layers."""
    rng = np.random.default_rng(seed)
    sizes = [SIZE, *hidden, len(LABELS)]
    arrays = {
        "means": rng.normal(size=SIZE),
        "deviations": rng.uniform(0.5, 2.0, size=SIZE),
        "activation": np.array(activation),
    }
    for index in range(len(sizes) - 1):
        arrays[f"weights{index}"] = rng.normal(
            size=(sizes[index], sizes[index + 1])
        )
        arrays[f"biases{index}"] = rng.normal(size=sizes[index + 1])
    return arrays


def write_folder(folder, arrays, labels=LABELS, **changes):
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "formatVersion": 1,
        "family": "mlp",
        "labels": labels,
        "normalization": {"points": 64, "version": 1},
        "someExtraField": 1,
    }
    data.update(changes)
    (folder / "classifier.json").write_text(json.dumps(data))
    np.savez(folder / "model.npz", **arrays)
    return folder


def hand_model(activation):
    """Weights that make the result easy to compute by hand."""
    arrays = {
        "means": np.zeros(SIZE),
        "deviations": np.ones(SIZE),
        "activation": np.array(activation),
    }
    first = np.zeros((SIZE, 2))
    first[0, 0] = 1.0  # unit 0 reads input 0
    first[1, 1] = 1.0  # unit 1 reads input 1
    arrays["weights0"] = first
    arrays["biases0"] = np.array([0.0, 0.0])
    arrays["weights1"] = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
    arrays["biases1"] = np.array([0.0, 0.0, 0.5])
    return arrays


def softmax(scores):
    scores = np.asarray(scores, dtype=float)
    exponentials = np.exp(scores - scores.max())
    return exponentials / exponentials.sum()


@pytest.mark.parametrize("activation", ["relu", "tanh"])
def test_probabilities_match_hand_computation(activation):
    classifier = MlpClassifier(hand_model(activation), LABELS, 64)
    gesture = np.zeros(SIZE)
    gesture[0], gesture[1] = 2.0, -1.0
    hidden = (
        np.array([2.0, 0.0])
        if activation == "relu"
        else np.tanh(np.array([2.0, -1.0]))
    )
    scores = [hidden[0], hidden[1], -hidden[0] - hidden[1] + 0.5]
    prediction = classifier.predict(gesture)
    assert prediction.probabilities == pytest.approx(softmax(scores))
    assert prediction.label == LABELS[int(np.argmax(scores))]
    assert prediction.confidence == pytest.approx(max(softmax(scores)))


def test_scaling_is_applied_before_the_first_layer():
    arrays = hand_model("relu")
    arrays["means"][0] = 1.0
    arrays["deviations"][0] = 2.0
    classifier = MlpClassifier(arrays, LABELS, 64)
    gesture = np.zeros(SIZE)
    gesture[0] = 5.0  # scaled to (5 - 1) / 2 = 2
    gesture[1] = 0.0
    scores = [2.0, 0.0, -2.0 + 0.5]
    assert classifier.predict(gesture).probabilities == pytest.approx(
        softmax(scores)
    )


def test_large_outputs_do_not_overflow():
    arrays = small_arrays()
    arrays["biases1"] = np.array([1e4, -1e4, 0.0])
    classifier = MlpClassifier(arrays, LABELS, 64)
    probabilities = classifier.predict_probabilities(np.zeros((2, SIZE)))
    assert np.all(np.isfinite(probabilities))
    assert probabilities.sum(axis=1) == pytest.approx([1.0, 1.0])
    assert classifier.predict(np.zeros(SIZE)).label == LABELS[0]


def test_batch_and_single_agree():
    classifier = MlpClassifier(small_arrays("tanh"), LABELS, 64)
    gestures = np.random.default_rng(1).normal(size=(5, SIZE))
    batch = classifier.predict(gestures)
    for gesture, predicted in zip(gestures, batch, strict=True):
        single = classifier.predict(gesture)
        assert single.label == predicted.label
        assert single.probabilities == pytest.approx(predicted.probabilities)


def test_load_finds_the_family_without_registration(tmp_path):
    arrays = small_arrays()
    folder = write_folder(tmp_path / "model", arrays)
    assert "mlp" in classifiers.registered_families()
    loaded = classifiers.load(folder)
    direct = MlpClassifier(arrays, LABELS, 64)
    gesture = np.random.default_rng(2).normal(size=SIZE)
    assert loaded.predict(gesture).probabilities == pytest.approx(
        direct.predict(gesture).probabilities
    )
    assert loaded.info["some_extra_field"] == 1


def test_loading_needs_no_torch(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)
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
        (drop("weights1"), "weights1"),
        (drop("biases0"), "biases0"),
        (drop("activation"), "activation"),
        (replace("weights0", np.zeros((SIZE - 1, 4))), "weights0"),
        (replace("weights1", np.zeros((5, 3))), "weights1"),
        (replace("biases0", np.zeros(5)), "biases0"),
        (replace("weights2", np.zeros((3, 2))), "2 labels|3 outputs|2 outputs"),
        (replace("means", np.zeros(SIZE - 1)), "means"),
        (replace("deviations", np.zeros(SIZE)), "zero"),
        (replace("activation", np.array("sigmoid")), "sigmoid"),
    ],
)
def test_invalid_model_is_rejected(tmp_path, change, message):
    arrays = small_arrays()
    change(arrays)
    if "weights2" in arrays:
        arrays["biases2"] = np.zeros(arrays["weights2"].shape[1])
    folder = write_folder(tmp_path / "model", arrays)
    with pytest.raises(InvalidClassifierFileError, match=message):
        classifiers.load(folder)


def test_model_with_wrong_label_count_is_rejected(tmp_path):
    folder = write_folder(
        tmp_path / "model", small_arrays(), labels=LABELS + ["extra"]
    )
    with pytest.raises(InvalidClassifierFileError, match="4 labels"):
        classifiers.load(folder)


def test_missing_model_file_is_rejected(tmp_path):
    folder = write_folder(tmp_path / "model", small_arrays())
    (folder / "model.npz").unlink()
    with pytest.raises(InvalidClassifierFileError, match="model.npz"):
        classifiers.load(folder)


def test_pickled_object_arrays_are_never_loaded(tmp_path):
    folder = write_folder(tmp_path / "model", small_arrays())
    arrays = small_arrays()
    arrays["means"] = np.array([object()] * SIZE, dtype=object)
    np.savez(folder / "model.npz", **arrays)  # pickles the object array
    with pytest.raises(InvalidClassifierFileError):
        classifiers.load(folder)
