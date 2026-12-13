import json
from pathlib import Path

import pytest

from wand_core import classifiers
from wand_core.testing.datasets import write_synthetic_dataset
from wand_train import definitions
from wand_train.cli import main
from wand_train.data import builder
from wand_train.explore.enumerate import (
    check_against_trainer,
    enumerate_candidates,
)
from wand_train.trainers.builtin import register_builtin_families
from wand_train.trainers.registry import get_trainer

EXPERIMENTS = Path(__file__).parents[2] / "experiments" / "mlp"


@pytest.fixture(autouse=True)
def families():
    register_builtin_families()


@pytest.mark.parametrize(
    ("name", "count"), [("mlp-coarse", 27), ("mlp-fine", 48)]
)
def test_definitions_load_and_enumerate(name, count):
    definition = definitions.load(EXPERIMENTS / f"{name}.json")
    assert definition.name == name
    assert definition.family == "mlp"
    assert len(enumerate_candidates(definition)) == count


@pytest.mark.parametrize("name", ["mlp-coarse", "mlp-fine"])
def test_every_candidate_is_accepted_by_the_trainer(name):
    definition = definitions.load(EXPERIMENTS / f"{name}.json")
    trainer = get_trainer("mlp")
    check_against_trainer(definition, trainer)  # raises if one is invalid
    for candidate in enumerate_candidates(definition):
        trainer.validate(candidate)


def test_a_reduced_coarse_definition_explores_trains_and_loads(
    tmp_path, capsys
):
    write_synthetic_dataset(
        tmp_path / "data" / "ann", authors=("ann", "bob"), samples_per_shape=12
    )
    builder.build([tmp_path / "data" / "ann"], tmp_path / "td", root=tmp_path)

    data = json.loads((EXPERIMENTS / "mlp-coarse.json").read_text())
    data["name"] = "mlp-small"
    data["validation"]["folds"] = 2
    data["hyperparameters"] = {
        "hiddenLayers": [1],
        "hiddenUnits": [8, 16],
        "learningRate": [0.01],
        "maxEpochs": [5],
    }
    path = tmp_path / "mlp-small.json"
    path.write_text(json.dumps(data))

    reports, models = tmp_path / "reports", tmp_path / "models"
    common = ["--training-data", str(tmp_path / "td")]
    assert main(["explore", str(path), *common, "--reports", str(reports)]) == 0
    (run,) = (reports / "mlp" / "exploration").iterdir()
    assert run.name.endswith("-mlp-small")
    for name in ("definition.json", "run.json", "results.csv", "report.md"):
        assert (run / name).is_file()
    assert len(enumerate_candidates(definitions.load(path))) == 2

    status = main(
        [
            "train",
            str(run),
            *common,
            "--reports",
            str(reports),
            "--models",
            str(models),
        ]
    )
    assert status == 0, capsys.readouterr()
    (model,) = (models / "mlp").iterdir()
    (training,) = (reports / "mlp" / "training").iterdir()
    assert (training / "report.md").is_file()
    assert (training / "metrics.csv").is_file()
    loaded = classifiers.load(model)
    assert len(loaded.labels) > 1
