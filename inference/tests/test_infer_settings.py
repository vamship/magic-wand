from pathlib import Path

import pytest
import yaml

from wand_core.settings import SettingsError, VisionSettings, load_profile
from wand_infer import settings

GOOD_ACTIONS = {
    "strictness": 0.5,
    "thresholdRange": {"min": 0.4, "max": 0.9},
    "default": {"effect": "sparkle", "color": "#ffd166", "sound": "chime"},
    "spells": {
        "alohomora": {"effect": "ripple", "color": "#f2c14e", "sound": None}
    },
}
GOOD_WANDS = {
    "wands": [
        {"id": "a", "name": "A", "color": "#ff0000"},
        {
            "id": "b",
            "name": "B",
            "color": "#00ff00",
            "vision": {"hueCenter": 60},
        },
    ]
}


def write(folder: Path, name: str, data: dict) -> Path:
    path = folder / name
    path.write_text(yaml.safe_dump(data))
    return path


def actions_with(**changes):
    data = {**GOOD_ACTIONS, **changes}
    return data


# --- inference.yaml -----------------------------------------------------------


def test_defaults_apply_without_a_file(tmp_path):
    loaded = settings.load_inference_settings(tmp_path)
    assert loaded.models_location == "models"
    assert loaded.model == "mock"
    assert loaded.profile is None
    assert (loaded.server.host, loaded.server.port) == ("127.0.0.1", 8001)
    assert (loaded.camera.width, loaded.camera.height) == (640, 480)
    assert loaded.mirror_preview is True
    assert loaded.history_size == 10


def test_local_file_replaces_values_key_by_key(tmp_path):
    write(
        tmp_path, "inference.yaml", {"historySize": 5, "server": {"port": 9000}}
    )
    write(tmp_path, "inference.local.yaml", {"server": {"port": 9100}})
    loaded = settings.load_inference_settings(tmp_path)
    assert loaded.history_size == 5
    assert loaded.server.port == 9100
    assert loaded.server.host == "127.0.0.1"


@pytest.mark.parametrize(
    "data, key",
    [
        ({"historySize": 0}, "historySize"),
        ({"bogus": 1}, "bogus"),
        ({"server": {"port": 0}}, "server.port"),
        ({"modelsLocation": ""}, "modelsLocation"),
    ],
)
def test_invalid_inference_settings_name_file_and_key(tmp_path, data, key):
    write(tmp_path, "inference.yaml", data)
    with pytest.raises(SettingsError) as error:
        settings.load_inference_settings(tmp_path)
    assert "inference.yaml" in str(error.value)
    assert key in str(error.value)


# --- actions.yaml -------------------------------------------------------------


def load_actions_from(tmp_path, data):
    write(tmp_path, "actions.yaml", data)
    return settings.load_actions(tmp_path)


def test_valid_actions_load(tmp_path):
    actions = load_actions_from(tmp_path, GOOD_ACTIONS)
    assert actions.strictness == 0.5
    assert actions.action_for("alohomora").effect == "ripple"
    assert actions.action_for("unknown").effect == "sparkle"


def test_threshold_follows_strictness(tmp_path):
    actions = load_actions_from(tmp_path, GOOD_ACTIONS)
    assert actions.threshold_for(0) == pytest.approx(0.4)
    assert actions.threshold_for(1) == pytest.approx(0.9)
    assert actions.threshold_for(0.5) == pytest.approx(0.65)
    with pytest.raises(ValueError):
        actions.threshold_for(1.5)


def bad_default(**changes):
    return {"default": {**GOOD_ACTIONS["default"], **changes}}


@pytest.mark.parametrize(
    "changes, key",
    [
        ({"strictness": None}, "strictness"),
        ({"strictness": 1.5}, "strictness"),
        ({"thresholdRange": {"min": -0.1, "max": 0.9}}, "thresholdRange.min"),
        ({"thresholdRange": {"min": 0.5, "max": 1.2}}, "thresholdRange.max"),
        ({"thresholdRange": {"min": 0.9, "max": 0.5}}, "thresholdRange"),
        (bad_default(effect="explode"), "effect"),
        (bad_default(sound="gong"), "sound"),
        (bad_default(sound=3), "sound"),
        (bad_default(color="red"), "color"),
        ({"surprise": 1}, "surprise"),
        (
            {
                "spells": {
                    "x": {"effect": "flash", "color": "#000000", "huh": 1}
                }
            },
            "huh",
        ),
    ],
)
def test_invalid_actions_name_file_and_key(tmp_path, changes, key):
    data = actions_with(**changes)
    if changes.get("strictness", 0) is None:
        del data["strictness"]
    write(tmp_path, "actions.yaml", data)
    with pytest.raises(SettingsError) as error:
        settings.load_actions(tmp_path)
    assert "actions.yaml" in str(error.value)
    assert key in str(error.value)


def test_label_warnings(tmp_path):
    actions = load_actions_from(tmp_path, GOOD_ACTIONS)
    warnings = settings.label_warnings(actions, ["alohomora", "reparo"])
    assert len(warnings) == 1 and "reparo" in warnings[0]
    warnings = settings.label_warnings(actions, ["reparo"])
    assert any("alohomora" in w and "not a spell" in w for w in warnings)
    assert settings.label_warnings(actions, ["alohomora"]) == []


# --- wands.yaml ---------------------------------------------------------------


def test_wands_load_and_apply_over_defaults(tmp_path):
    write(tmp_path, "wands.yaml", GOOD_WANDS)
    wands = settings.load_wands(tmp_path)
    assert [w.id for w in wands.wands] == ["a", "b"]
    base = VisionSettings()
    assert wands.get("a").vision_settings(base) == base
    assert wands.get("b").vision_settings(base).hue_center == 60
    assert wands.get("zzz") is None


@pytest.mark.parametrize(
    "wand, key",
    [
        ({"name": "A", "color": "#ff0000"}, "id"),
        ({"id": "a", "color": "#ff0000"}, "name"),
        ({"id": "a", "name": "A", "color": "red"}, "color"),
        (
            {"id": "a", "name": "A", "color": "#ff0000", "vision": {"huee": 1}},
            "huee",
        ),
        (
            {
                "id": "a",
                "name": "A",
                "color": "#ff0000",
                "vision": {"hueCenter": 999},
            },
            "hueCenter",
        ),
    ],
)
def test_invalid_wands_name_file_and_key(tmp_path, wand, key):
    write(tmp_path, "wands.yaml", {"wands": [wand]})
    with pytest.raises(SettingsError) as error:
        settings.load_wands(tmp_path)
    assert "wands.yaml" in str(error.value)
    assert key in str(error.value)


def test_duplicate_wand_ids_are_refused(tmp_path):
    wand = {"id": "a", "name": "A", "color": "#ff0000"}
    write(tmp_path, "wands.yaml", {"wands": [wand, wand]})
    with pytest.raises(SettingsError, match="duplicate id"):
        settings.load_wands(tmp_path)


# --- labels and the shipped files --------------------------------------------


def test_load_labels(tmp_path):
    write(tmp_path, "labels.yaml", {"labels": [{"id": "a", "name": "Aa"}]})
    assert settings.load_labels(tmp_path) == {"a": "Aa"}


def test_shipped_files_load_and_cover_every_label(repository_config):
    inference = settings.load_inference_settings(repository_config)
    actions = settings.load_actions(repository_config)
    wands = settings.load_wands(repository_config)
    labels = settings.load_labels(repository_config)
    assert inference.model.startswith(("mock", "mlp-"))
    assert settings.label_warnings(actions, list(labels)) == []
    assert len(wands.wands) >= 2


def test_shipped_wands_match_the_defaults_and_the_yellow_profile(
    repository_config,
):
    from wand_core.settings import load_vision

    wands = settings.load_wands(repository_config)
    defaults = load_vision(repository_config)
    assert wands.get("ember").vision_settings(defaults) == defaults
    yellow = load_profile(repository_config, "mac-camera-yellow").vision
    assert wands.get("sunbeam").vision_settings(defaults) == yellow
