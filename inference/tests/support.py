"""Helpers for tests: classifier folders and config folders."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from wand_core.normalize import output_size, settings

LABELS = ["alohomora", "reparo", "silencio"]


def write_mlp(
    folder: Path,
    labels: list[str] = LABELS,
    accuracy: float | None = 0.9,
    seed: int = 0,
    **description_changes,
) -> Path:
    """Write a small real classifier of the ``mlp`` family (numpy only)."""
    rng = np.random.default_rng(seed)
    size = output_size()
    folder.mkdir(parents=True, exist_ok=True)
    np.savez(
        folder / "model.npz",
        means=np.zeros(size),
        deviations=np.ones(size),
        activation=np.array("relu"),
        weights0=rng.normal(0, 0.1, (size, 8)),
        biases0=np.zeros(8),
        weights1=rng.normal(0, 0.1, (8, len(labels))),
        biases1=np.zeros(len(labels)),
    )
    description = {
        "formatVersion": 1,
        "family": "mlp",
        "labels": labels,
        "normalization": settings(),
    }
    if accuracy is not None:
        description["metrics"] = {"accuracy": accuracy}
    description.update(description_changes)
    (folder / "classifier.json").write_text(json.dumps(description))
    return folder


# --- Synthetic scenes --------------------------------------------------------

FPS = 30.0


def scene_frames(centers, style=None, fps: float = FPS, start_s: float = 0.0):
    """Frames of a disc at each center (``None`` hides it): (image, time)."""
    from wand_core.testing.synthetic import SceneStyle, render_frame

    style = style or SceneStyle()
    rng = np.random.default_rng(style.seed)
    return [
        (render_frame(style, center, rng), start_s + index / fps)
        for index, center in enumerate(centers)
    ]


def rest(point, frames):
    return [tuple(point)] * frames
