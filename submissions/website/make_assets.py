"""Make the images of the Magic Wand page on mrunalnshah.github.io.

Run from the repository root:

    uv run python submissions/website/make_assets.py

It writes ``submissions/website/assets/cv/magic-wand/``, ready to copy into
the website. Figures come from the report's ``make_figures.py`` on the
website's cream background, sized for its 700 px column; the animations
come from the slide deck's ``visuals.py``.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "assets" / "cv" / "magic-wand"
DECK = ROOT / "submissions" / "presentation" / "build"
CREAM = "#f2efe7"


def load_report_figures():
    path = ROOT / "submissions" / "final-report" / "make_figures.py"
    spec = importlib.util.spec_from_file_location("make_figures", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def report_figures() -> None:
    """Report figures on cream, at a width that keeps text readable."""
    figures = load_report_figures()
    figures.TEXT_WIDTH = 5.4  # narrower figure: larger text at 700 px
    plt.rcParams.update({"savefig.facecolor": CREAM})
    names = {
        "arch-inference": "architecture",
        "spell-gallery": "spells",
        "backward-spells": "backward",
        "confusion-models": "confusion",
        "rejection-curves": "rejection",
    }

    def save(figure, name: str) -> None:
        if name in names:
            target = OUT / f"{names[name]}.png"
            figure.savefig(target, dpi=200)
            print("wrote", target.name)
        plt.close(figure)

    figures.save = save
    table = figures.load()
    figures.arch_inference()
    figures.spell_gallery(table)
    figures.backward(table)
    figures.model_confusions()
    figures.TEXT_WIDTH = 6.5  # its two panel titles need the full width
    figures.rejection_curves()


def animations() -> None:
    """The deck's animations, and a web-sized pipeline."""
    subprocess.run(
        [sys.executable, str(DECK / "visuals.py"), str(OUT), "--web"],
        check=True,
        cwd=ROOT,
    )
    (OUT / "pipeline-web.gif").replace(OUT / "pipeline.gif")
    shutil.copy(DECK / "assets" / "normalize.gif", OUT / "normalize.gif")
    shutil.copy(DECK / "screens" / "ui-browse.jpg", OUT / "collection.jpg")
    # The thumbnail: the hero animation at 600 x 450, the site's 4:3.
    hero = Image.open(DECK / "assets" / "hero.gif")
    frames, durations = [], []
    for frame in ImageSequence.Iterator(hero):
        durations.append(frame.info.get("duration", 40))
        frames.append(frame.convert("RGB").resize((600, 450), Image.LANCZOS))
    palette = frames[-1].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    quantized = [
        f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames
    ]
    quantized[0].save(
        OUT / "thumb.gif",
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print("wrote thumb.gif")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    report_figures()
    animations()
    for path in sorted(OUT.iterdir()):
        print(f"{path.name:18} {path.stat().st_size / 1e3:7.0f} KB")
