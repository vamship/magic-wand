import random
import shutil
from pathlib import Path

import pytest
from support import shaded_ball_frame

from wand_core.settings import MotionSettings, VisionSettings
from wand_infer import wandshop
from wand_infer.detector import Detector
from wand_infer.settings import load_wands
from wand_infer.wandshop import COLORS, WOODS, NameTakenError, WandError

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config"


@pytest.fixture
def config(tmp_path):
    folder = tmp_path / "config"
    shutil.copytree(
        REPO_CONFIG, folder, ignore=shutil.ignore_patterns("*.local.yaml")
    )
    return folder


def test_a_suggestion_is_a_word_of_the_color_and_a_wood():
    rng = random.Random(1)
    for color, info in COLORS.items():
        for _ in range(20):
            word, wood = wandshop.suggest_name(color, rng).split()
            assert word in info["words"] and wood in WOODS


def test_suggestions_vary_and_a_seed_repeats_them():
    names = {wandshop.suggest_name("green") for _ in range(60)}
    assert len(names) > 5
    first = [wandshop.suggest_name("blue", random.Random(7)) for _ in range(3)]
    assert first[0] == first[1] == first[2]


def test_an_unknown_color_is_refused():
    with pytest.raises(WandError, match="unknown color"):
        wandshop.suggest_name("purple")
    with pytest.raises(WandError, match="unknown color"):
        wandshop.register_wand(Path("."), "purple", "Lilac Elm")


def test_a_registered_wand_is_listed_kept_and_never_in_the_main_file(config):
    before = (config / "wands.yaml").read_text()
    wand = wandshop.register_wand(config, "pink", "  Rose   Elm ")
    assert wand.id == "rose-elm" and wand.name == "Rose Elm"
    wands = load_wands(config).wands
    assert wands[-1].id == "rose-elm"
    assert [w.id for w in wands[:-1]] == [
        w.id for w in load_wands(config).wands[:-1]
    ]
    assert wands[-1].ball_color == "pink"
    assert (config / "wands.local.yaml").exists()
    assert (config / "wands.yaml").read_text() == before
    wandshop.register_wand(config, "blue", "Azure Oak")
    ids = [w.id for w in load_wands(config).wands]
    assert ids[-2:] == ["rose-elm", "azure-oak"]  # kept in order


def test_the_built_in_wands_stay_when_there_are_registered_ones(config):
    built_in = [w.id for w in load_wands(config).wands]
    wandshop.register_wand(config, "green", "Moss Yew")
    assert [w.id for w in load_wands(config).wands][: len(built_in)] == built_in


@pytest.mark.parametrize(
    "name", ["Ember Oak", "ember oak", "EMBER  OAK", "ember-oak"]
)
def test_a_name_used_already_is_refused(config, name):
    with pytest.raises(NameTakenError, match="Ember Oak"):
        wandshop.register_wand(config, "orange", name)


def test_a_new_name_is_refused_twice(config):
    wandshop.register_wand(config, "pink", "Rose Elm")
    with pytest.raises(NameTakenError):
        wandshop.register_wand(config, "pink", "rose elm")


@pytest.mark.parametrize("name", ["", "   ", "!!!", "x" * 41])
def test_a_name_that_cannot_be_used_is_refused(config, name):
    with pytest.raises(WandError):
        wandshop.register_wand(config, "pink", name)
    assert not (config / "wands.local.yaml").exists()


HUES = {"pink": 168, "blue": 110, "orange": 15, "yellow": 27, "green": 60}


@pytest.mark.parametrize("color", list(COLORS))
def test_each_colors_starting_settings_find_a_ball_of_that_color(config, color):
    wand = wandshop.register_wand(config, color, f"{color} test")
    vision = wand.vision_settings(VisionSettings())
    image = shaded_ball_frame(hue=HUES[color])
    detector = Detector(vision, MotionSettings(), (640, 480), False)
    found = [detector.process(image, i / 30).detection.found for i in range(3)]
    assert found[-1], color


def test_a_color_does_not_find_a_ball_of_another(config):
    wand = wandshop.register_wand(config, "blue", "Blue Test")
    vision = wand.vision_settings(VisionSettings())
    image = shaded_ball_frame(hue=HUES["green"])
    detector = Detector(vision, MotionSettings(), (640, 480), False)
    assert not detector.process(image, 0.0).detection.found
