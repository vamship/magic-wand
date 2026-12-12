import json
import shutil

import pytest
from support import LABELS, write_mlp

from wand_core.sources import CameraInfo
from wand_infer.catalog import Catalog, ModelNotUsableError
from wand_infer.settings import MOCK_MODEL


@pytest.fixture
def config(tmp_path, repository_config):
    """A config folder holding the real spell patterns."""
    folder = tmp_path / "config"
    folder.mkdir()
    shutil.copy(repository_config / "spell-patterns.json", folder)
    return folder


def make_catalog(config, models, lister=None):
    return Catalog(config, models, lister or (lambda: []))


def test_models_list_the_mock_first_then_each_folder(config, tmp_path):
    models = tmp_path / "models"
    write_mlp(models / "mlp" / "mlp-2", accuracy=0.8)
    write_mlp(models / "mlp" / "mlp-1", accuracy=0.95)
    listed = make_catalog(config, models).models()
    assert [m.id for m in listed] == [MOCK_MODEL, "mlp-1", "mlp-2"]
    mock, first, second = listed
    assert mock.mock and mock.usable and mock.family == "mock"
    assert len(mock.labels) == 7
    assert (first.family, first.labels, first.accuracy) == (
        "mlp",
        tuple(LABELS),
        0.95,
    )
    assert first.usable and first.reason is None and not first.mock
    assert second.accuracy == 0.8


def test_a_missing_models_folder_lists_only_the_mock(config, tmp_path):
    listed = make_catalog(config, tmp_path / "nowhere").models()
    assert [m.id for m in listed] == [MOCK_MODEL]
    assert listed[0].usable


def test_unusable_models_are_listed_with_their_reasons(config, tmp_path):
    models = tmp_path / "models"
    write_mlp(models / "mlp" / "good")
    write_mlp(models / "mlp" / "oldformat", formatVersion=9)
    write_mlp(
        models / "mlp" / "badnorm", normalization={"points": 32, "version": 1}
    )
    write_mlp(models / "mlp" / "nofile")
    (models / "mlp" / "nofile" / "model.npz").unlink()
    listed = {m.id: m for m in make_catalog(config, models).models()}
    assert listed["good"].usable
    reasons = []
    for name in ("oldformat", "badnorm", "nofile"):
        info = listed[name]
        assert not info.usable
        assert info.reason
        reasons.append(info.reason)
    assert len(set(reasons)) == 3
    assert "format version" in listed["oldformat"].reason
    assert "normalization" in listed["badnorm"].reason


def test_an_unreadable_description_is_listed_as_unusable(config, tmp_path):
    folder = tmp_path / "models" / "mlp" / "broken"
    folder.mkdir(parents=True)
    (folder / "classifier.json").write_text("not json")
    info = make_catalog(config, tmp_path / "models").models()[1]
    assert info.id == "broken" and not info.usable and info.family == "mlp"


def test_the_mock_is_unusable_without_patterns(tmp_path):
    empty = tmp_path / "config"
    empty.mkdir()
    mock = make_catalog(empty, tmp_path / "models").models()[0]
    assert mock.mock and not mock.usable
    assert "cannot read" in mock.reason


def test_load_model(config, tmp_path):
    models = tmp_path / "models"
    write_mlp(models / "mlp" / "mlp-1")
    write_mlp(models / "mlp" / "bad", formatVersion=9)
    catalog = make_catalog(config, models)
    assert catalog.load_model("mlp-1").labels == tuple(LABELS)
    assert len(catalog.load_model(MOCK_MODEL).labels) == 7
    with pytest.raises(ModelNotUsableError, match="format version"):
        catalog.load_model("bad")
    with pytest.raises(ModelNotUsableError, match="no model"):
        catalog.load_model("none")


def test_profiles_list_by_name(config):
    catalog = make_catalog(config, config)
    assert catalog.profiles() == []
    (config / "profiles").mkdir()
    for name in ("b", "a"):
        (config / "profiles" / f"{name}.yaml").write_text("{}")
    (config / "profiles" / "note.txt").write_text("")
    assert catalog.profiles() == ["a", "b"]


def test_cameras_are_read_once_until_refreshed(config):
    calls = []

    def lister():
        calls.append(1)
        return [CameraInfo(0, None, "index:0")]

    catalog = make_catalog(config, config, lister)
    assert catalog.cameras()[0].device_id == "index:0"
    catalog.cameras()
    assert len(calls) == 1
    catalog.cameras(refresh=True)
    assert len(calls) == 2


def test_the_description_file_is_json(config):
    # The helper writes what the library reads.
    folder = write_mlp(config / "m")
    assert (
        json.loads((folder / "classifier.json").read_text())["family"] == "mlp"
    )
