import json
import subprocess
import sys

import numpy as np
import pytest

from wand_core import normalize
from wand_infer import cli, spellbook
from wand_infer.spellbook import (
    STEP_COUNT,
    MockClassifier,
    Pattern,
    PatternsError,
)

LABELS = ["circle", "line", "zigzag"]


def make_steps(label: str, rng: np.random.Generator, noise: float = 0.0):
    t = np.linspace(0, 1, STEP_COUNT + 1)
    if label == "circle":
        path = np.column_stack(
            [0.1 * np.cos(2 * np.pi * t), 0.1 * np.sin(2 * np.pi * t)]
        )
    elif label == "line":
        path = np.column_stack([0.3 * t, 0 * t])
    else:
        path = np.column_stack([0.3 * t, 0.08 * np.abs(((4 * t) % 2) - 1)])
    steps = np.diff(path, axis=0) + rng.normal(0, noise, (STEP_COUNT, 2))
    return steps


def normalized(steps: np.ndarray, duration: float = 1.0) -> np.ndarray:
    magnitude = np.hypot(steps[:, 0], steps[:, 1])
    return np.concatenate(
        [np.column_stack([steps, magnitude]).ravel(), [duration]]
    )


@pytest.fixture
def training_data(tmp_path):
    import pandas as pd

    rng = np.random.default_rng(1)
    rows = []
    for label in LABELS:
        for index in range(9):
            steps = make_steps(label, rng, noise=0.002)
            # The last sample of each label is far from the others.
            if index == 8:
                steps = steps + 0.05
            rows.append(
                {
                    "label": label,
                    "durationS": 1.0 + 0.1 * index,
                    "steps": normalized(steps)[:-1].tolist(),
                }
            )
    folder = tmp_path / "training-data"
    folder.mkdir()
    pd.DataFrame(rows).to_parquet(folder / "gestures.parquet", index=False)
    (folder / "gestures.json").write_text(
        json.dumps(
            {
                "formatVersion": 1,
                "fingerprint": "abc123",
                "normalization": normalize.settings(),
            }
        )
    )
    return folder


def test_build_picks_the_sample_nearest_the_mean(training_data):
    patterns = spellbook.build_patterns(training_data, LABELS)
    assert patterns.fingerprint == "abc123"
    rng = np.random.default_rng(1)
    assert list(patterns.patterns) == LABELS
    for label in LABELS:
        pattern = patterns.patterns[label]
        assert pattern.steps.shape == (STEP_COUNT, 2)
        # The distant sample was not chosen: the pattern is near the clean path.
        clean = make_steps(label, rng)
        assert np.abs(pattern.steps - clean).max() < 0.02


def test_written_patterns_are_read_back(training_data, tmp_path):
    patterns = spellbook.build_patterns(training_data, LABELS)
    path = tmp_path / "patterns.json"
    spellbook.write_patterns(path, patterns)
    loaded = spellbook.load_patterns(path, LABELS)
    assert loaded.fingerprint == "abc123"
    for label in LABELS:
        assert np.allclose(
            loaded.patterns[label].steps,
            patterns.patterns[label].steps,
            atol=1e-5,
        )


def test_build_needs_every_label(training_data):
    with pytest.raises(PatternsError, match="no gesture of 'missing'"):
        spellbook.build_patterns(training_data, [*LABELS, "missing"])


def test_command_writes_the_file(training_data, tmp_path, capsys):
    config = tmp_path / "config"
    config.mkdir()
    (config / "labels.yaml").write_text(
        "labels:\n"
        + "".join(f"  - id: {name}\n    name: {name}\n" for name in LABELS)
    )
    assert (
        cli.main(
            [
                "patterns",
                "build",
                "--training-data",
                str(training_data),
                "--config",
                str(config),
            ]
        )
        == 0
    )
    assert (config / "spell-patterns.json").is_file()
    assert "3 spells" in capsys.readouterr().out


def good_file(tmp_path, **changes):
    steps = [[0.01, 0.0]] * STEP_COUNT
    data = {
        "formatVersion": 1,
        "fingerprint": "f",
        "normalization": normalize.settings(),
        "patterns": {"a": {"steps": steps, "durationS": 1.0}},
    }
    data.update(changes)
    path = tmp_path / "p.json"
    path.write_text(json.dumps(data))
    return path


def test_a_good_file_loads(tmp_path):
    assert spellbook.load_patterns(good_file(tmp_path), ["a"]).labels == ["a"]


@pytest.mark.parametrize(
    "changes, text",
    [
        ({"formatVersion": 2}, "formatVersion"),
        ({"normalization": {"points": 32, "version": 1}}, "normalization"),
        ({"normalization": {"points": 64, "version": 9}}, "normalization"),
        ({"patterns": {"a": {"steps": [[0, 0]] * 5, "durationS": 1}}}, "pairs"),
        ({"patterns": {"a": {"durationS": 1}}}, "needs steps"),
        ({"patterns": {}}, "patterns"),
    ],
)
def test_bad_files_are_refused(tmp_path, changes, text):
    with pytest.raises(PatternsError, match=text):
        spellbook.load_patterns(good_file(tmp_path, **changes))


def test_a_missing_label_is_refused(tmp_path):
    with pytest.raises(PatternsError, match="no pattern for b"):
        spellbook.load_patterns(good_file(tmp_path), ["a", "b"])


def test_a_missing_file_is_refused(tmp_path):
    with pytest.raises(PatternsError, match="cannot read"):
        spellbook.load_patterns(tmp_path / "none.json")


def test_points_fit_the_unit_square_and_start_at_the_path_start():
    steps = np.tile([[0.02, -0.01]], (STEP_COUNT, 1))
    points = spellbook.pattern_points(Pattern(steps, 1.0))
    array = np.array(points)
    assert len(points) == STEP_COUNT + 1
    assert array.min() >= 0 and array.max() <= 1 + 1e-9
    assert array.max() == pytest.approx(1.0)
    # The path goes right and up, so it starts at the left and the bottom.
    assert array[0][0] == pytest.approx(0.0)
    assert array[0][1] == pytest.approx(array[:, 1].max())


# --- The mock model on the real patterns --------------------------------------


@pytest.fixture(scope="module")
def real_patterns():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "config"
    return spellbook.load_patterns(root / "spell-patterns.json")


def test_committed_patterns_cover_the_labels_and_match_the_training_data(
    repository_config,
):
    from wand_infer.settings import load_labels

    patterns = spellbook.load_patterns(
        repository_config / "spell-patterns.json",
        list(load_labels(repository_config)),
    )
    info = json.loads(
        (
            repository_config.parent / "training-data" / "gestures.json"
        ).read_text()
    )
    assert patterns.fingerprint == info["fingerprint"]


def test_mock_recognizes_every_pattern(real_patterns):
    mock = MockClassifier(real_patterns)
    gestures = np.stack(
        [
            normalized(p.steps, p.duration_s)
            for p in real_patterns.patterns.values()
        ]
    )
    predictions = mock.predict(gestures)
    for label, prediction in zip(real_patterns.labels, predictions):
        assert prediction.label == label
        assert prediction.confidence >= 0.9
        assert prediction.probabilities.sum() == pytest.approx(1.0)


def test_mock_batch_equals_single(real_patterns):
    mock = MockClassifier(real_patterns)
    rng = np.random.default_rng(3)
    gestures = np.stack(
        [normalized(rng.normal(0, 0.02, (STEP_COUNT, 2))) for _ in range(4)]
    )
    batch = mock.predict(gestures)
    for gesture, expected in zip(gestures, batch):
        single = mock.predict(gesture)
        assert single.label == expected.label
        assert np.allclose(single.probabilities, expected.probabilities)


def test_mock_is_less_sure_of_random_motion(real_patterns):
    mock = MockClassifier(real_patterns)
    rng = np.random.default_rng(5)
    confidences = [
        mock.predict(
            normalized(rng.normal(0, 0.03, (STEP_COUNT, 2)))
        ).confidence
        for _ in range(40)
    ]
    assert max(confidences) < 0.9


def test_mock_gives_a_noisy_pattern_a_lower_confidence(real_patterns):
    mock = MockClassifier(real_patterns)
    rng = np.random.default_rng(7)
    label = real_patterns.labels[0]
    pattern = real_patterns.patterns[label]
    clean = mock.predict(normalized(pattern.steps)).confidence
    noisy = mock.predict(
        normalized(pattern.steps + rng.normal(0, 0.01, pattern.steps.shape))
    ).confidence
    assert noisy < clean


def test_application_modules_do_not_import_pyarrow():
    code = (
        "import sys, wand_infer.cli, wand_infer.spellbook, wand_infer.settings;"
        "sys.exit('pyarrow' in sys.modules)"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
