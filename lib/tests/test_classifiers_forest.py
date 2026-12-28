import json
import sys

import numpy as np
import pytest

from wand_core import classifiers
from wand_core.classifiers import ForestClassifier, InvalidClassifierFileError
from wand_core.normalize import output_size

LABELS = ["alohomora", "reparo", "silencio"]
SIZE = output_size(64)
THIRD = [1 / 3, 1 / 3, 1 / 3]


def hand_forest():
    """Two trees on the first two inputs.

    Tree 0 (nodes 0 to 2): input 0 <= 0.5 ? leaf 1 : leaf 2.
    Tree 1 (nodes 3 to 7): input 1 <= 0 ? leaf 4 : node 5;
    node 5: input 0 <= 2 ? leaf 6 : leaf 7.
    """
    return {
        "roots": np.array([0, 3]),
        "features": np.array([0, -1, -1, 1, -1, 0, -1, -1]),
        "thresholds": np.array([0.5, -2, -2, 0.0, -2, 2.0, -2, -2]),
        "leftChildren": np.array([1, -1, -1, 4, -1, 6, -1, -1]),
        "rightChildren": np.array([2, -1, -1, 5, -1, 7, -1, -1]),
        "shares": np.array(
            [
                THIRD,
                [1.0, 0.0, 0.0],
                [0.0, 0.5, 0.5],
                THIRD,
                [0.0, 1.0, 0.0],
                THIRD,
                [0.0, 0.0, 1.0],
                [0.5, 0.5, 0.0],
            ]
        ),
    }


def random_forest_arrays(trees=4, depth=3, labels=3, seed=0):
    """Full binary trees of the given depth with random splits."""
    rng = np.random.default_rng(seed)
    per_tree = 2 ** (depth + 1) - 1
    roots, features, thresholds, left, right, shares = [], [], [], [], [], []
    for tree in range(trees):
        start = tree * per_tree
        roots.append(start)
        for node in range(per_tree):
            if node < per_tree // 2:  # inner node
                features.append(int(rng.integers(SIZE)))
                thresholds.append(float(rng.normal()))
                left.append(start + 2 * node + 1)
                right.append(start + 2 * node + 2)
            else:
                features.append(-1)
                thresholds.append(-2.0)
                left.append(-1)
                right.append(-1)
            share = rng.uniform(size=labels)
            shares.append(share / share.sum())
    return {
        "roots": np.array(roots),
        "features": np.array(features),
        "thresholds": np.array(thresholds),
        "leftChildren": np.array(left),
        "rightChildren": np.array(right),
        "shares": np.array(shares),
    }


def write_folder(folder, arrays, labels=LABELS, **changes):
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "formatVersion": 1,
        "family": "forest",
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


@pytest.mark.parametrize(
    ("gesture", "expected"),
    [
        # tree 0: 0.5 <= 0.5, left; tree 1: 1 > 0, then 0.5 <= 2, node 6
        ((0.5, 1.0), [0.5, 0.0, 0.5]),
        # tree 0: right; tree 1: -1 <= 0, node 4
        ((3.0, -1.0), [0.0, 0.75, 0.25]),
        # tree 0: right; tree 1: 1 > 0, then 3 > 2, node 7
        ((3.0, 1.0), [0.25, 0.5, 0.25]),
    ],
)
def test_probabilities_match_hand_computation(gesture, expected):
    classifier = ForestClassifier(hand_forest(), LABELS, 64)
    prediction = classifier.predict(unit(*gesture))
    assert prediction.probabilities == pytest.approx(expected)
    assert prediction.label == LABELS[int(np.argmax(expected))]
    assert prediction.confidence == pytest.approx(max(expected))


def test_values_are_compared_in_single_precision():
    arrays = hand_forest()
    arrays["thresholds"][0] = 0.1
    classifier = ForestClassifier(arrays, LABELS, 64)
    # float32(0.1) is just above 0.1, so the solver sends it right.
    leaves = classifier.leaves(unit(0.1, -1.0)[None, :])
    assert leaves[0, 0] == 2
    assert classifier.leaves(unit(0.09, -1.0)[None, :])[0, 0] == 1


def test_two_labels_match_hand_computation():
    arrays = {
        "roots": np.array([0, 3]),
        "features": np.array([2, -1, -1, -1]),
        "thresholds": np.array([0.0, -2, -2, -2]),
        "leftChildren": np.array([1, -1, -1, -1]),
        "rightChildren": np.array([2, -1, -1, -1]),
        "shares": np.array([[0.5, 0.5], [0.9, 0.1], [0.2, 0.8], [0.6, 0.4]]),
    }
    classifier = ForestClassifier(arrays, LABELS[:2], 64)
    gesture = np.zeros(SIZE)
    gesture[2] = 1.0  # right in tree 0; tree 1 is a single leaf
    assert classifier.predict(gesture).probabilities == pytest.approx(
        [(0.2 + 0.6) / 2, (0.8 + 0.4) / 2]
    )


def test_batch_and_single_agree_and_sum_to_one():
    classifier = ForestClassifier(random_forest_arrays(), LABELS, 64)
    gestures = np.random.default_rng(1).normal(size=(300, SIZE))
    batch = classifier.predict_probabilities(gestures)  # more than a batch
    assert batch.sum(axis=1) == pytest.approx(np.ones(300), abs=1e-6)
    for row in (0, 1, 299):
        single = classifier.predict(gestures[row])
        assert single.probabilities == pytest.approx(batch[row])


def test_load_finds_the_family_without_registration(tmp_path):
    arrays = random_forest_arrays()
    folder = write_folder(tmp_path / "model", arrays)
    assert "forest" in classifiers.registered_families()
    loaded = classifiers.load(folder)
    direct = ForestClassifier(arrays, LABELS, 64)
    gestures = np.random.default_rng(2).normal(size=(4, SIZE))
    assert loaded.predict_probabilities(gestures) == pytest.approx(
        direct.predict_probabilities(gestures)
    )
    assert loaded.info["some_extra_field"] == 1


def test_loading_needs_no_sklearn(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "sklearn", None)
    folder = write_folder(tmp_path / "model", random_forest_arrays())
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


def set_entry(name, index, value):
    def change(arrays):
        arrays[name] = arrays[name].copy()
        arrays[name][index] = value

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (drop("roots"), "roots"),
        (drop("features"), "features"),
        (drop("thresholds"), "thresholds"),
        (drop("leftChildren"), "leftChildren"),
        (drop("rightChildren"), "rightChildren"),
        (drop("shares"), "shares"),
        (replace("roots", np.array([], dtype=int)), "at least one tree"),
        (replace("roots", np.array([0.0, 3.0])), "integers"),
        (replace("roots", np.array([1, 3])), "start at 0"),
        (replace("roots", np.array([0, 9])), "below 8"),
        (replace("roots", np.array([0, 3, 3])), "increase"),
        (replace("features", np.zeros(8)), "integers"),
        (replace("thresholds", np.zeros(7)), "thresholds"),
        (replace("leftChildren", np.zeros(7, dtype=int)), "leftChildren"),
        (replace("shares", np.zeros((8, 2))), "shares"),
        (set_entry("leftChildren", 1, 2), "leaf"),
        (set_entry("features", 0, SIZE), "input"),
        (set_entry("features", 0, -2), "input"),
        (set_entry("leftChildren", 5, 5), "after its node"),
        (set_entry("rightChildren", 0, 4), "same tree"),
        (set_entry("thresholds", 0, np.inf), "finite"),
        (set_entry("shares", 1, [1.5, -0.5, 0.0]), "negative"),
        (set_entry("shares", 1, [0.5, 0.0, 0.0]), "sum to 1"),
    ],
)
def test_invalid_model_is_rejected(tmp_path, change, message):
    arrays = hand_forest()
    change(arrays)
    folder = write_folder(tmp_path / "model", arrays)
    with pytest.raises(InvalidClassifierFileError, match=message):
        classifiers.load(folder)


def test_model_with_wrong_label_count_is_rejected(tmp_path):
    folder = write_folder(
        tmp_path / "model", hand_forest(), labels=LABELS + ["extra"]
    )
    with pytest.raises(InvalidClassifierFileError, match="shape"):
        classifiers.load(folder)


def test_model_with_one_label_is_rejected(tmp_path):
    folder = write_folder(tmp_path / "model", hand_forest(), labels=["one"])
    with pytest.raises(InvalidClassifierFileError, match="two labels"):
        classifiers.load(folder)


def test_missing_model_file_is_rejected(tmp_path):
    folder = write_folder(tmp_path / "model", hand_forest())
    (folder / "model.npz").unlink()
    with pytest.raises(InvalidClassifierFileError, match="model.npz"):
        classifiers.load(folder)


def test_pickled_object_arrays_are_never_loaded(tmp_path):
    folder = write_folder(tmp_path / "model", hand_forest())
    arrays = hand_forest()
    arrays["shares"] = np.array([object()] * 8, dtype=object)
    np.savez(folder / "model.npz", **arrays)  # pickles the object array
    with pytest.raises(InvalidClassifierFileError):
        classifiers.load(folder)
