"""Registering wands: the colors, the name suggestions and the local file.

A wand the wizard registers is written to ``config/wands.local.yaml`` (not in
git), which is read after ``wands.yaml`` (``inference/docs/design.md``
section 3.1a).
"""

from __future__ import annotations

import random
import re
from pathlib import Path
from typing import Any

import yaml

from wand_core.settings import SettingsError, camel_keys, read_yaml
from wand_infer.settings import WANDS_LOCAL_FILE, Wand, load_wands

# The ball colors that can be registered: how each is drawn on the shelf, the
# words its names are made of, and the vision settings that differ from the
# defaults (``vision.yaml``), which the Attunement refines.
COLORS: dict[str, dict[str, Any]] = {
    "pink": {
        "display": "#f06ba8",
        "words": ["Rose", "Blush", "Peony", "Coral"],
        "vision": {"hue_center": 168, "hue_half_width": 8, "sat_min": 60},
    },
    "blue": {
        "display": "#3b82d6",
        "words": ["Azure", "Sapphire", "Cobalt", "Indigo"],
        "vision": {"hue_center": 110, "hue_half_width": 10, "sat_min": 90},
    },
    "orange": {
        "display": "#f28c28",
        "words": ["Ember", "Amber", "Marigold", "Copper"],
        "vision": {},
    },
    "yellow": {
        "display": "#f2d024",
        "words": ["Sunbeam", "Saffron", "Citrine", "Honey"],
        "vision": {
            "hue_center": 27,
            "hue_half_width": 8,
            "sat_min": 86,
            "sat_max": 190,
            "val_min": 181,
            "val_max": 255,
        },
    },
    "green": {
        "display": "#4caf50",
        "words": ["Verdant", "Emerald", "Moss", "Jade"],
        "vision": {"hue_center": 60, "hue_half_width": 12, "sat_min": 80},
    },
}
WOODS = [
    "Oak", "Willow", "Elm", "Ash", "Birch",
    "Holly", "Yew", "Rowan", "Cedar", "Hazel",
]  # fmt: skip


class WandError(ValueError):
    """A wand that cannot be registered; the message says why."""


class NameTakenError(WandError):
    """The name, or the id made from it, is used already."""


def suggest_name(color: str, rng: random.Random | None = None) -> str:
    """A name of a word of the color and a wood, chosen at random."""
    if color not in COLORS:
        raise WandError(
            f"unknown color {color!r}; the colors are {', '.join(COLORS)}"
        )
    rng = rng or random.Random()
    return f"{rng.choice(COLORS[color]['words'])} {rng.choice(WOODS)}"


def wand_id(name: str) -> str:
    """The name in lower case, with dashes between its words."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def register_wand(config_dir: Path, color: str, name: str) -> Wand:
    """Register a wand of ``color`` named ``name``; written to the local file.

    Raises ``WandError`` (or ``NameTakenError``) with the reason.
    """
    if color not in COLORS:
        raise WandError(
            f"unknown color {color!r}; the colors are {', '.join(COLORS)}"
        )
    name = " ".join(name.split())
    ident = wand_id(name)
    if not name or not ident:
        raise WandError("the wand needs a name, with letters or digits")
    if len(name) > 40:
        raise WandError("the name is too long (at most 40 characters)")
    for existing in load_wands(config_dir).wands:
        if ident in (existing.id, wand_id(existing.name)):
            raise NameTakenError(f"there is a wand named {existing.name!r}")
    info = COLORS[color]
    wand = Wand(
        id=ident,
        name=name,
        description=f"A {color} ball on a wand you registered.",
        color=info["display"],
        vision=dict(info["vision"]),
    )
    path = Path(config_dir) / WANDS_LOCAL_FILE
    try:
        data = read_yaml(path) if path.exists() else {}
    except SettingsError as error:
        raise WandError(str(error)) from error
    entries = list(data.get("wands") or [])
    entries.append(_as_entry(wand, color))
    path.write_text(yaml.safe_dump({"wands": entries}, sort_keys=False))
    return wand


def _as_entry(wand: Wand, color: str) -> dict[str, Any]:
    return {
        "id": wand.id,
        "name": wand.name,
        "description": wand.description,
        "color": wand.color,
        "vision": camel_keys(dict(wand.vision)),
        "ballColor": color,
    }
