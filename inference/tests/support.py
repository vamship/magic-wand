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


def shaded_ball_frame(center=(0.5, 0.5), hue=15, extras=(), size=(640, 480)):
    """A gray frame with a shaded ball (highlight, body, shadow).

    ``extras`` are flat discs: ((h, s, v), (x, y), radius as a fraction of
    the frame height).
    """
    import cv2

    from wand_core.testing.synthetic import hsv_color

    width, height = size
    frame = np.full((height, width, 3), 110, np.uint8)
    cx, cy, r = center[0] * width, center[1] * height, 0.1 * height
    ys, xs = np.mgrid[0:height, 0:width]
    inside = np.hypot(xs - cx, ys - cy) <= r
    lit = np.clip(
        1.0 - np.hypot(xs - (cx - r * 0.4), ys - (cy - r * 0.4)) / (r * 1.7),
        0,
        1,
    )
    hsv = np.zeros((height, width, 3), np.uint8)
    hsv[..., 0] = hue
    hsv[..., 1] = (120 + 100 * (1 - lit)).clip(0, 255)
    hsv[..., 2] = (110 + 130 * lit).clip(0, 255)
    ball = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    frame[inside] = ball[inside]
    for color, (x, y), radius in extras:
        cv2.circle(
            frame,
            (round(x * width), round(y * height)),
            round(radius * height),
            hsv_color(*color),
            -1,
        )
    return frame


def tiles_over(center=(0.5, 0.5), size=0.04):
    """Three tiles over a shaded ball's highlight, body and shadow."""
    cx, cy = center
    spots = [(cx - 0.03, cy - 0.04), (cx, cy), (cx + 0.04, cy + 0.05)]
    return [(x - size, y - size, x + size, y + size) for x, y in spots]
