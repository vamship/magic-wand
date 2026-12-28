import json
from pathlib import Path

import pandas as pd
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

EXPERIMENTS = Path(__file__).parents[2] / "experiments" / "logreg"


@pytest.fixture(autouse=True)
def families():
    register_builtin_families()


@pytest.mark.parametrize(
    ("name", "count"), [("logreg-coarse", 8), ("logreg-fine", 7)]
)
def test_definitions_load_and_enumerate(name, count):
    definition = definitions.load(EXPERIMENTS / f"{name}.json")
    assert definition.name == name
    assert definition.family == "logreg"
    assert len(enumerate_candidates(definition)) == count


@pytest.mark.parametrize("name", ["logreg-coarse", "logreg-fine"])
def test_every_candidate_is_accepted_by_the_trainer(name):
    definition = definitions.load(EXPERIMENTS / f"{name}.json")
    trainer = get_trainer("logreg")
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

    data = json.loads((EXPERIMENTS / "logreg-coarse.json").read_text())
    data["name"] = "logreg-small"
    data["validation"]["folds"] = 2
    data["hyperparameters"] = {"c": [0.1, 1], "maxIterations": [200]}
    path = tmp_path / "logreg-small.json"
    path.write_text(json.dumps(data))

    reports, models = tmp_path / "reports", tmp_path / "models"
    common = ["--training-data", str(tmp_path / "td")]
    assert main(["explore", str(path), *common, "--reports", str(reports)]) == 0
    (run,) = (reports / "logreg" / "exploration").iterdir()
    assert run.name.endswith("-logreg-small")
    for name in ("definition.json", "run.json", "results.csv", "report.md"):
        assert (run / name).is_file()
    assert len(enumerate_candidates(definitions.load(path))) == 2
    results = pd.read_csv(run / "results.csv")
    assert sorted(set(results["candidate"])) == [1, 2]
    assert len(results) == 4  # two candidates by two folds
    assert "macro_precision" in results.columns
    capsys.readouterr()
    assert main(["show", str(run), "--reports", str(reports)]) == 0
    assert "log_loss" in capsys.readouterr().out  # the ranking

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
    (model,) = (models / "logreg").iterdir()
    (training,) = (reports / "logreg" / "training").iterdir()
    assert (training / "report.md").is_file()
    assert (training / "metrics.csv").is_file()
    loaded = classifiers.load(model)
    assert len(loaded.labels) > 1
