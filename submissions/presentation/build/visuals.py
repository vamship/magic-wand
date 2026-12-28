"""Real-data visuals for the Nightfall deck.

Run from the repository root:

    uv run python submissions/presentation/build/visuals.py \
        submissions/presentation/build/assets

Every number comes from the repository: the training data, the session
settings, the shared library (segmenter and normalizer) and Vamshi's MLP
run (predictions and metrics, seed 7536).
"""

import glob
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import hsv_to_rgb  # noqa: E402
from PIL import Image  # noqa: E402

from wand_core import normalize  # noqa: E402
from wand_core.casing import snake_keys  # noqa: E402
from wand_core.motion.segmenter import Segmenter  # noqa: E402
from wand_core.settings import MotionSettings  # noqa: E402
from wand_core.types import Gesture, TipDetection  # noqa: E402

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SUP = "/System/Library/Fonts/Supplemental/"
for name in [
    "Arial.ttf",
    "Arial Bold.ttf",
    "Georgia.ttf",
    "Georgia Bold.ttf",
    "Georgia Italic.ttf",
]:
    font_manager.fontManager.addfont(SUP + name)
plt.rcParams.update({"font.family": "Arial", "font.size": 13})

# Nightfall palette
CARD = "#130F3A"
INK = "#F7F3FF"
MUTED = "#A99FD6"
GOLD = "#FFC857"
AMBER = "#FF9F43"
TEAL = "#3FD1C7"
PINK = "#FF6B9A"
LILAC = "#B8A6FF"
GRID = "#2E2766"

SPELLS = [
    "alohomora",
    "aparecum",
    "expelliarmus",
    "herbivicus",
    "reparo",
    "revelio",
    "silencio",
]
HERO = "e220de40-4c24-4355-b189-a44fb060f103-0056"
GAPPY = "3789c590-c209-4558-be57-324153204dbd-0054"
MLP = Path("reports/mlp/training/mlp-20261213-102720")
FOREST = Path("reports/forest/training/forest-20261212-205957")

table = pd.read_parquet("training-data/gestures.parquet")
predictions = pd.read_parquet(MLP / "predictions.parquet")


def session_of(row):
    path = glob.glob(f"data/*/sessions/{row.sessionId}/session.json")[0]
    return json.loads(Path(path).read_text())


def view(row):
    """Mirrored, in frame-heights, as the caster sees it."""
    aspect = row.frameWidth / row.frameHeight
    x = (1.0 - np.asarray(row.rawX)) * aspect
    y = np.asarray(row.rawY)
    return np.asarray(row.rawTimeS), x, y


def canvas(fig):
    fig.canvas.draw()
    return Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3])


def save_gif(frames, name, durations):
    """One palette for every frame, so the background never flickers."""
    step = max(1, len(frames) // 24)
    sample = frames[::step]
    w, h = sample[0].size
    swatches = [
        CARD,
        INK,
        MUTED,
        GOLD,
        AMBER,
        TEAL,
        PINK,
        LILAC,
        GRID,
        "#1B1650",
        "#262061",
        "#6B4226",
    ]
    montage = Image.new("RGB", (w, h * len(sample) + 40 * len(swatches)))
    for i, frame in enumerate(sample):
        montage.paste(frame, (0, h * i))
    for i, color in enumerate(swatches):
        montage.paste(
            color,
            (0, h * len(sample) + 40 * i, w, h * len(sample) + 40 * (i + 1)),
        )
    palette = montage.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    quantized = [
        f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames
    ]
    quantized[0].save(
        OUT / name,
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )
    print(
        "wrote",
        name,
        len(frames),
        "frames",
        round((OUT / name).stat().st_size / 1e6, 2),
        "MB",
    )


def glow_line(ax, x, y, color, width=4.0):
    for w, a in [(width * 5, 0.06), (width * 3, 0.12), (width * 1.8, 0.25)]:
        ax.plot(
            x,
            y,
            color=color,
            lw=w,
            alpha=a,
            solid_capstyle="round",
            solid_joinstyle="round",
        )
    ax.plot(
        x,
        y,
        color=color,
        lw=width,
        solid_capstyle="round",
        solid_joinstyle="round",
    )
    ax.plot(
        x, y, color="white", lw=width * 0.35, alpha=0.85, solid_capstyle="round"
    )


def glow_dot(ax, x, y, color, size=14):
    for s, a in [(size * 4, 0.08), (size * 2.6, 0.16), (size * 1.6, 0.3)]:
        ax.plot(x, y, "o", ms=s, color=color, alpha=a, mec="none")
    ax.plot(x, y, "o", ms=size, color=color, mec="none")
    ax.plot(
        x - 0.004,
        y - 0.004,
        "o",
        ms=size * 0.3,
        color="white",
        alpha=0.8,
        mec="none",
    )


def stars(ax, n, seed, xlim, ylim):
    rng = np.random.default_rng(seed)
    ax.scatter(
        rng.uniform(*xlim, n),
        rng.uniform(*ylim, n),
        s=rng.uniform(0.5, 4, n),
        color="white",
        alpha=rng.uniform(0.15, 0.6, n),
        lw=0,
    )


def bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_facecolor(CARD)


hero = table[table.sampleId == HERO].iloc[0]
hero_session = session_of(hero)
hero_pred = predictions[(predictions.sampleId == HERO)]
hero_probs = np.asarray(
    hero_pred[hero_pred.kind == "spell"].iloc[0].probabilities
)
hero_back = hero_pred[hero_pred.kind == "backward"].iloc[0]
hue = hero_session["visionSettings"]["hueCenter"] * 2 / 360  # OpenCV 0-180
BALL = hsv_to_rgb([hue, 0.75, 1.0])


# --- 1. Hero: the gesture drawn in real time --------------------------------


def hero_gif():
    t, x, y = view(hero)
    fps = 25
    end = t[-1]
    times = list(np.arange(0, end + 1e-9, 1 / fps)) + [end] * 1
    hold = 40
    pad = 0.12
    xlim = (x.min() - pad - 0.05, x.max() + pad + 0.05)
    ylim = (y.max() + pad + 0.05, y.min() - pad - 0.05)
    span = max(xlim[1] - xlim[0], ylim[0] - ylim[1])
    cx, cy = np.mean(xlim), np.mean(ylim)
    xlim = (cx - span * 0.62, cx + span * 0.62)
    ylim = (cy + span * 0.42, cy - span * 0.58)
    frames, durations = [], []
    conf = hero_probs.max()

    def draw(tau, reveal):
        fig = plt.figure(figsize=(9.6, 7.2), dpi=100, facecolor=CARD)
        ax = fig.add_axes([0, 0, 1, 1])
        bare(ax)
        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
        stars(ax, 70, 4, xlim, (ylim[1], ylim[0]))
        k = np.searchsorted(t, tau, side="right")
        px, py = list(x[:k]), list(y[:k])
        if k < len(t):
            f = (tau - t[k - 1]) / (t[k] - t[k - 1])
            px.append(x[k - 1] + f * (x[k] - x[k - 1]))
            py.append(y[k - 1] + f * (y[k] - y[k - 1]))
        if len(px) > 1:
            glow_line(ax, px, py, GOLD, 5)
        hx, hy = px[-1], py[-1]
        # the stick, held from the lower right
        ax.plot(
            [hx, hx + span * 0.32],
            [hy, hy + span * 0.42],
            color="#6B4226",
            lw=9,
            solid_capstyle="round",
            zorder=4,
        )
        glow_dot(ax, hx, hy, BALL, 18)
        ax.text(
            0.03,
            0.04,
            f"t = {tau:4.2f} s",
            transform=ax.transAxes,
            color=MUTED,
            fontsize=15,
            family="Arial",
        )
        if reveal > 0:
            a = min(1.0, reveal)
            ax.text(
                0.5,
                0.88,
                "alohomora",
                transform=ax.transAxes,
                ha="center",
                color=GOLD,
                alpha=a,
                fontsize=46,
                family="Georgia",
                weight="bold",
            )
            ax.text(
                0.5,
                0.80,
                f"MLP confidence {conf * 100:.2f}%",
                transform=ax.transAxes,
                ha="center",
                color=INK,
                alpha=a,
                fontsize=18,
            )
        image = canvas(fig)
        plt.close(fig)
        return image

    for tau in times:
        frames.append(draw(tau, 0))
        durations.append(int(1000 / fps))
    for i in range(hold):
        frames.append(draw(end, (i + 1) / 8))
        durations.append(60)
    durations[-1] = 1200
    save_gif(frames, "hero.gif", durations)


# --- 2. Pipeline: the architecture running on the gesture ------------------


def replay_through_segmenter():
    """Feed the recorded positions to the library's segmenter, with the
    wand held still before and after, as it was when recorded."""
    motion = MotionSettings.model_validate(
        snake_keys(hero_session["motionSettings"])
    )
    seg = Segmenter(motion, frame_size=(hero.frameWidth, hero.frameHeight))
    t = np.asarray(hero.rawTimeS)
    fx, fy = np.asarray(hero.rawX), np.asarray(hero.rawY)
    dt = 1 / hero_session["camera"]["actual"]["fps"]
    pre = np.arange(-0.8, 0, dt)
    post = t[-1] + np.arange(dt, 0.9, dt)
    stream = (
        [(s, fx[0], fy[0]) for s in pre]
        + list(zip(t, fx, fy))
        + [(s, fx[-1], fy[-1]) for s in post]
    )
    rows, gesture_at = [], None
    for s, hx, hy in stream:
        update = seg.update(
            TipDetection(
                timestamp_s=float(s),
                found=True,
                horizontal=float(hx),
                vertical=float(hy),
                radius=0.02,
            )
        )
        rows.append((s, hx, hy, update.speed, update.state.value))
        if isinstance(update.result, Gesture) and gesture_at is None:
            gesture_at = s
    return (
        pd.DataFrame(rows, columns=["t", "x", "y", "speed", "state"]),
        gesture_at,
        motion,
    )


def pipeline_frame_layout(web):
    """Panel rectangles, titles, arrows and sizes for the pipeline GIF.

    ``web`` is a 2 x 3 "snake" for a 700 px web column (top row left to
    right, down, bottom row right to left); otherwise one row for a slide.
    """
    if not web:
        width, gap, left = 0.13, 0.0372, 0.012
        rects = [[left + k * (width + gap), 0.1, width, 0.66] for k in range(6)]
        arrows = []
        for k in range(5):
            xa = left + (k + 1) * (width + gap) - gap + 0.003
            arrows.append(
                (
                    (xa, 0.43),
                    (xa + gap - 0.008, 0.43),
                    (xa + (gap - 0.006) / 2, 0.38),
                )
            )
        return {
            "figsize": (18, 6),
            "rects": rects,
            "arrows": arrows,
            "title_size": 17,
            "title_gap": 0.1,
            "scale": 1.0,
        }
    cols, w = [0.02, 0.37, 0.72], 0.26
    top, bottom, h = 0.555, 0.065, 0.31
    rects = [
        [cols[0], top, w, h],
        [cols[1], top, w, h],
        [cols[2], top, w, h],
        [cols[2], bottom, w, h],
        [cols[1], bottom, w, h],
        [cols[0], bottom, w, h],
    ]
    mid_top, mid_bottom = top + h / 2, bottom + h / 2
    arrows = [
        (
            (cols[0] + w + 0.008, mid_top),
            (cols[1] - 0.008, mid_top),
            ((cols[0] + w + cols[1]) / 2, mid_top - 0.035),
        ),
        (
            (cols[1] + w + 0.008, mid_top),
            (cols[2] - 0.008, mid_top),
            ((cols[1] + w + cols[2]) / 2, mid_top - 0.035),
        ),
        (
            (cols[2] + w / 2, top - 0.01),
            (cols[2] + w / 2, bottom + h + 0.055),
            (cols[2] + w / 2 - 0.075, (top + bottom + h) / 2 + 0.03),
        ),
        (
            (cols[2] - 0.008, mid_bottom),
            (cols[1] + w + 0.008, mid_bottom),
            ((cols[1] + w + cols[2]) / 2, mid_bottom - 0.035),
        ),
        (
            (cols[1] - 0.008, mid_bottom),
            (cols[0] + w + 0.008, mid_bottom),
            ((cols[0] + w + cols[1]) / 2, mid_bottom - 0.035),
        ),
    ]
    return {
        "figsize": (7.0, 6.6),
        "rects": rects,
        "arrows": arrows,
        "title_size": 12.5,
        "title_gap": 0.012,
        "scale": 0.95,
    }


def pipeline_gif(web=False, name="pipeline.gif"):
    lay = pipeline_frame_layout(web)
    stream, gesture_at, motion = replay_through_segmenter()
    aspect = hero.frameWidth / hero.frameHeight
    t, x, y = view(hero)
    vector = normalize.normalize(
        hero.rawTimeS,
        1.0 - np.asarray(hero.rawX),
        hero.rawY,
        (hero.frameWidth, hero.frameHeight),
    )
    steps = vector[:-1].reshape(-1, 3)
    moments = np.linspace(t[0], t[-1], 64)
    rx, ry = np.interp(moments, t, x), np.interp(moments, t, y)
    fps = 15
    timeline = list(np.arange(stream.t.iloc[0], stream.t.iloc[-1], 1 / fps))
    after = [timeline[-1]] * 45
    names = [
        "1  Camera",
        "2  Vision",
        "3  Motion detection",
        "4  Normalization",
        "5  Classifier",
        "6  Action trigger",
    ]
    flows = [
        "frame",
        "tip\nx, y, t",
        "gesture",
        "190\nnumbers",
        "spell +\nconf.",
    ]
    frames, durations = [], []
    vmax = stream.speed.max() * 1.1
    order = np.argsort(hero_probs)[::-1]
    best = SPELLS[int(np.argmax(hero_probs))]

    for i, tau in enumerate(timeline + after):
        late = max(0, i - len(timeline) + 1)  # frames after the stream
        clock = tau + late / fps
        since = (
            (clock - gesture_at) if gesture_at and clock >= gesture_at else -1
        )
        fig = plt.figure(figsize=lay["figsize"], dpi=100, facecolor=CARD)
        axes = [fig.add_axes(rect) for rect in lay["rects"]]
        for k, ax in enumerate(axes):
            bare(ax)
            ax.set_facecolor("#1B1650")
            rx0, ry0, rw, rh = lay["rects"][k]
            fig.text(
                rx0 + rw / 2,
                ry0 + rh + lay["title_gap"],
                names[k],
                ha="center",
                va="bottom",
                color=GOLD,
                fontsize=lay["title_size"],
                family="Georgia",
                weight="bold",
            )
        for k, (start, end, label_at) in enumerate(lay["arrows"]):
            fig.patches.append(
                matplotlib.patches.FancyArrowPatch(
                    start,
                    end,
                    arrowstyle="simple,head_length=0.9,head_width=1.1,"
                    "tail_width=0.45",
                    mutation_scale=14,
                    color=AMBER,
                    transform=fig.transFigure,
                )
            )
            fig.text(
                *label_at,
                flows[k],
                ha="center",
                va="top",
                color=MUTED,
                fontsize=10 * lay["scale"],
                linespacing=1.05,
            )
        now = stream[stream.t <= tau]
        cur = now.iloc[-1]
        cx = (1 - cur.x) * aspect

        # 1 camera: the frame and the ball where the tracker saw it
        ax = axes[0]
        ax.set_xlim(0, aspect)
        ax.set_ylim(1, 0)
        ax.add_patch(
            matplotlib.patches.Rectangle(
                (0.03, 0.03), aspect - 0.06, 0.94, fill=False, ec=GRID, lw=2
            )
        )
        glow_dot(ax, cx, cur.y, BALL, 13)
        ax.text(
            aspect / 2,
            0.93,
            "640 x 480, 30 fps",
            ha="center",
            color=MUTED,
            fontsize=10,
        )

        # 2 vision: the color band chosen at calibration
        ax = axes[1]
        ax.set_xlim(-1.3, 1.3)
        ax.set_ylim(-1.3, 1.3)
        ax.set_aspect("equal")
        for h in np.linspace(0, 1, 120, endpoint=False):
            inside = (
                abs(h - hue)
                <= hero_session["visionSettings"]["hueHalfWidth"] * 2 / 360
            )
            ax.add_patch(
                matplotlib.patches.Wedge(
                    (0, 0.15),
                    0.95,
                    h * 360,
                    h * 360 + 3.1,
                    width=0.3,
                    color=hsv_to_rgb([h, 0.8, 1.0]),
                    alpha=1 if inside else 0.18,
                )
            )
        glow_dot(ax, 0, 0.15, BALL, 10)
        ax.text(
            0,
            -1.0,
            f"keep hue {hue * 360:.0f}° ± "
            f"{hero_session['visionSettings']['hueHalfWidth'] * 2}°",
            ha="center",
            color=INK,
            fontsize=11,
        )
        ax.text(
            0,
            -1.22,
            f"tip at ({1 - cur.x:.2f}, {cur.y:.2f})",
            ha="center",
            color=MUTED,
            fontsize=10,
        )

        # 3 motion detection: speed against the session's thresholds
        ax = axes[2]
        ax.set_xlim(stream.t.iloc[0], stream.t.iloc[-1])
        ax.set_ylim(0, vmax)
        ax.axhline(motion.start_speed, color=PINK, lw=1.2, ls="--")
        ax.axhline(motion.end_speed, color=TEAL, lw=1.2, ls="--")
        ax.text(
            stream.t.iloc[0] + 0.05,
            motion.start_speed + vmax * 0.02,
            "start",
            color=PINK,
            fontsize=9,
        )
        ax.text(
            stream.t.iloc[0] + 0.05,
            motion.end_speed + vmax * 0.02,
            "end",
            color=TEAL,
            fontsize=9,
        )
        moving = now[now.state == "motion"]
        if len(moving):
            ax.axvspan(
                moving.t.iloc[0], moving.t.iloc[-1], color=GOLD, alpha=0.12
            )
        ax.plot(now.t, now.speed, color=GOLD, lw=2)
        state = "GESTURE" if since >= 0 else cur.state.upper()
        ax.text(
            0.5,
            0.9,
            state,
            transform=ax.transAxes,
            ha="center",
            color=GOLD if state != "IDLE" else MUTED,
            fontsize=14,
            weight="bold",
        )
        ax.text(
            0.5,
            0.04,
            "speed (frame-heights/s)",
            transform=ax.transAxes,
            ha="center",
            color=MUTED,
            fontsize=9,
        )

        # 4 normalization: 64 points, then the 190-number strip
        ax = axes[3]
        ax.set_xlim(x.min() - 0.08, x.max() + 0.08)
        ax.set_ylim(y.max() + 0.35, y.min() - 0.08)
        if since >= 0:
            shown = min(64, int(since * 64 / 0.6) + 1)
            ax.plot(rx[:shown], ry[:shown], color=LILAC, lw=1, alpha=0.6)
            ax.scatter(rx[:shown], ry[:shown], s=12, color=GOLD, zorder=3)
            if since > 0.6:
                fill = min(63, int((since - 0.6) * 63 / 0.5) + 1)
                nx0, ny0, nw, nh = lay["rects"][3]
                strip = fig.add_axes(
                    [nx0 + 0.008, ny0 + nh * 0.05, nw - 0.016, nh * 0.18]
                )
                limit = np.abs(steps).max()
                shownsteps = np.full_like(steps.T, np.nan)
                shownsteps[:, :fill] = steps.T[:, :fill]
                strip.imshow(
                    shownsteps,
                    aspect="auto",
                    cmap="RdBu_r",
                    vmin=-limit,
                    vmax=limit,
                )
                strip.set_xticks([])
                strip.set_yticks([])
                strip.set_facecolor("#1B1650")
                for spine in strip.spines.values():
                    spine.set_visible(False)
        else:
            ax.text(
                0.5,
                0.5,
                "waiting for\na gesture",
                ha="center",
                va="center",
                transform=ax.transAxes,
                color=MUTED,
                fontsize=11,
            )

        # 5 classifier: Vamshi's MLP on this test gesture
        ax = axes[4]
        ax.set_xlim(0, 1.25)
        ax.set_ylim(7.2, -0.6)
        grow = 0 if since < 1.2 else min(1.0, (since - 1.2) / 0.5)
        for row, label in enumerate(SPELLS):
            p = hero_probs[row] * grow
            ax.barh(row, 1, color="#262061", height=0.62)
            ax.barh(row, p, color=GOLD if label == best else LILAC, height=0.62)
            ax.text(
                0.03,
                row,
                label,
                va="center",
                color=INK if p < 0.5 else CARD,
                fontsize=10,
            )
        if grow >= 1:
            ax.text(
                1.02,
                order[0],
                f"{hero_probs[order[0]] * 100:.2f}%",
                va="center",
                color=GOLD,
                fontsize=10,
            )

        # 6 action: cast, because the confidence clears the threshold
        ax = axes[5]
        ax.set_xlim(-1, 1)
        ax.set_ylim(-1, 1)
        if since >= 1.8:
            a = min(1.0, (since - 1.8) / 0.3)
            ax.set_aspect("equal", adjustable="datalim")
            for r, al in [(0.8, 0.08), (0.55, 0.16), (0.32, 0.3)]:
                ax.add_patch(
                    matplotlib.patches.Circle(
                        (0, 0.25), r, color=GOLD, alpha=al * a
                    )
                )
            angles = np.linspace(0, 2 * np.pi, 9)[:-1] + np.pi / 2
            radii = np.where(np.arange(8) % 2 == 0, 0.5, 0.12)
            ax.add_patch(
                matplotlib.patches.Polygon(
                    np.c_[
                        radii * np.cos(angles), 0.25 + radii * np.sin(angles)
                    ],
                    color=GOLD,
                    alpha=a,
                )
            )
            ax.text(
                0,
                -0.55,
                best,
                ha="center",
                color=GOLD,
                fontsize=18,
                family="Georgia",
                weight="bold",
                alpha=a,
            )
            ax.text(
                0,
                -0.8,
                "confidence over threshold: cast",
                ha="center",
                color=INK,
                fontsize=9.5,
                alpha=a,
            )
        else:
            ax.text(
                0, 0, "…", ha="center", va="center", color=MUTED, fontsize=30
            )
        frames.append(canvas(fig))
        plt.close(fig)
        durations.append(int(1000 / fps))
    durations[-1] = 2500
    save_gif(frames, name, durations)
    return stream, gesture_at


# --- 3. Normalization, step by step -----------------------------------------


def normalization_gif():
    row = table[table.sampleId == GAPPY].iloc[0]
    t, x, y = view(row)
    moments = np.linspace(t[0], t[-1], 64)
    rx, ry = np.interp(moments, t, x), np.interp(moments, t, y)
    vector = normalize.normalize(
        row.rawTimeS,
        1.0 - np.asarray(row.rawX),
        row.rawY,
        (row.frameWidth, row.frameHeight),
    )
    steps = vector[:-1].reshape(-1, 3)
    gap = int(np.argmax(np.diff(t)))
    captions = [
        f"1  Recorded: {len(t)} points, uneven in time "
        f"(tip lost for {np.diff(t)[gap] * 1000:.0f} ms)",
        "2  Resampled: 64 points, equally spaced in time",
        "3  Shifted: the start moves to (0, 0)",
        "4  Steps: 63 arrows, each (dx, dy, magnitude)",
        "5  The input: 63 x 3 + duration = 190 numbers",
    ]
    per = [22, 22, 18, 26, 30]
    frames, durations = [], []
    span = max(x.max() - x.min(), y.max() - y.min()) * 0.65
    for stage, count in enumerate(per):
        for k in range(count):
            f = min(1.0, (k + 1) / (count * 0.6))
            fig = plt.figure(figsize=(12, 6.2), dpi=100, facecolor=CARD)
            ax = fig.add_axes([0.04, 0.28, 0.92, 0.6])
            bare(ax)
            ax.set_aspect("equal")
            ax.set_xlim(x.mean() - span * 1.9, x.mean() + span * 1.9)
            ax.set_ylim(y.mean() + span, y.mean() - span)
            ax.plot(x, y, color=GRID, lw=6, alpha=0.6)
            if stage == 0:
                ax.plot(
                    x[gap : gap + 2],
                    y[gap : gap + 2],
                    color=PINK,
                    lw=2.5,
                    ls=(0, (3, 2)),
                )
                ax.scatter(
                    x, y, c=t, cmap="plasma", s=60, zorder=3, ec="white", lw=0.6
                )
            elif stage == 1:
                n = max(2, int(64 * f))
                ax.scatter(x, y, color=MUTED, s=20, alpha=0.4)
                ax.scatter(
                    rx[:n],
                    ry[:n],
                    c=moments[:n],
                    cmap="plasma",
                    vmin=t[0],
                    vmax=t[-1],
                    s=26,
                    zorder=3,
                )
            else:
                a = f if stage == 2 else 1.0
                ax.axhline(ry[0], color=GOLD, lw=1.2, alpha=0.6 * a)
                ax.axvline(rx[0], color=GOLD, lw=1.2, alpha=0.6 * a)
                ax.plot(
                    rx[0],
                    ry[0],
                    "o",
                    ms=16,
                    mfc="none",
                    mec=GOLD,
                    mew=2.5,
                    alpha=a,
                )
                ax.text(
                    rx[0] + 0.02,
                    ry[0] - 0.02,
                    "(0, 0)",
                    color=GOLD,
                    fontsize=15,
                    alpha=a,
                )
                if stage == 2:
                    ax.scatter(rx, ry, c=moments, cmap="plasma", s=26, zorder=3)
                else:
                    n = 63 if stage == 4 else max(1, int(63 * f))
                    ax.quiver(
                        rx[:n],
                        ry[:n],
                        np.diff(rx)[:n],
                        np.diff(ry)[:n],
                        color=GOLD,
                        angles="xy",
                        scale_units="xy",
                        scale=1,
                        width=0.0055,
                        headwidth=3.2,
                        headlength=3.6,
                        headaxislength=3.2,
                    )
            fig.text(
                0.04,
                0.93,
                captions[stage],
                color=GOLD,
                fontsize=19,
                family="Georgia",
                weight="bold",
            )
            if stage == 4:
                strip = fig.add_axes([0.1, 0.06, 0.8, 0.17])
                limit = np.abs(steps).max()
                fill = max(1, int(63 * f))
                shown = np.full_like(steps.T, np.nan)
                shown[:, :fill] = steps.T[:, :fill]
                strip.imshow(
                    shown, aspect="auto", cmap="RdBu_r", vmin=-limit, vmax=limit
                )
                strip.set_facecolor("#1B1650")
                strip.set_xticks([])
                strip.set_yticks(
                    [0, 1, 2], ["dx", "dy", "magnitude"], color=INK, fontsize=12
                )
                strip.tick_params(length=0)
                for spine in strip.spines.values():
                    spine.set_visible(False)
                fig.text(
                    0.91,
                    0.14,
                    f"+ {vector[-1]:.2f} s",
                    color=GOLD,
                    fontsize=16,
                    va="center",
                )
            frames.append(canvas(fig))
            plt.close(fig)
            durations.append(70)
        durations[-1] = 1400
    durations[-1] = 2600
    save_gif(frames, "normalize.gif", durations)


# --- 4. Static figures ------------------------------------------------------


def dark_axes(ax):
    ax.set_facecolor("none")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=12)
    ax.xaxis.label.set_color(INK)
    ax.yaxis.label.set_color(INK)
    ax.grid(color=GRID, lw=0.8)


def confusion_png():
    spells = predictions[predictions.kind == "spell"]
    matrix = (
        pd.crosstab(spells.correctLabel, spells.predictedLabel)
        .reindex(index=SPELLS, columns=SPELLS, fill_value=0)
        .to_numpy()
    )
    fig, ax = plt.subplots(figsize=(6.2, 5.6), dpi=200)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    for (r, c), v in np.ndenumerate(matrix):
        if r == c:
            ax.add_patch(
                matplotlib.patches.FancyBboxPatch(
                    (c - 0.44, r - 0.44),
                    0.88,
                    0.88,
                    boxstyle="round,pad=0,rounding_size=0.12",
                    color=GOLD,
                )
            )
            ax.text(
                c,
                r,
                str(v),
                ha="center",
                va="center",
                color=CARD,
                fontsize=12,
                weight="bold",
            )
        elif v:
            ax.add_patch(
                matplotlib.patches.FancyBboxPatch(
                    (c - 0.44, r - 0.44),
                    0.88,
                    0.88,
                    boxstyle="round,pad=0,rounding_size=0.12",
                    color=PINK,
                )
            )
            ax.text(
                c,
                r,
                str(v),
                ha="center",
                va="center",
                color=CARD,
                fontsize=13,
                weight="bold",
            )
        else:
            ax.add_patch(
                matplotlib.patches.FancyBboxPatch(
                    (c - 0.44, r - 0.44),
                    0.88,
                    0.88,
                    boxstyle="round,pad=0,rounding_size=0.12",
                    color="#221C5A",
                )
            )
    ax.set_xlim(-0.6, 6.6)
    ax.set_ylim(6.6, -0.6)
    short = [s[:4] for s in SPELLS]
    ax.set_xticks(range(7), short, color=INK, fontsize=12, rotation=0)
    ax.set_yticks(range(7), short, color=INK, fontsize=12)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xlabel("predicted", color=MUTED, fontsize=12)
    ax.set_ylabel("true spell", color=MUTED, fontsize=12)
    fig.savefig(OUT / "confusion.png", transparent=True, bbox_inches="tight")
    plt.close(fig)
    print("confusion errors", int(matrix.sum() - np.trace(matrix)))


def effect_png():
    runs = [
        "reports/mlp/exploration/20261213-101119-mlp-coarse",
        "reports/mlp/exploration/20261213-101734-mlp-fine",
    ]
    results = [pd.read_csv(Path(r) / "results.csv") for r in runs]
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.6), dpi=200, sharey=True)
    fig.patch.set_alpha(0)
    for ax, column, label in [
        (axes[0], "learning_rate", "learning rate"),
        (axes[1], "hidden_units", "hidden units"),
    ]:
        dark_axes(ax)
        for stage, res in enumerate(results):
            means = res.groupby("candidate").agg(
                v=(column, "first"),
                loss=("log_loss", "mean"),
                layers=("hidden_layers", "first"),
            )
            jitter = np.random.default_rng(stage).uniform(0.9, 1.1, len(means))
            ax.scatter(
                means.v * jitter,
                means.loss,
                s=34,
                lw=1.2,
                facecolor="none" if stage == 0 else LILAC,
                edgecolor=MUTED if stage == 0 else LILAC,
                alpha=0.9,
                label="coarse (27)" if stage == 0 else "fine (48)",
            )
        chosen = {"learning_rate": 1e-4, "hidden_units": 128}[column]
        ax.scatter(
            [chosen],
            [0.0140],
            marker="*",
            s=260,
            color=GOLD,
            zorder=5,
            label="chosen",
        )
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel(label, fontsize=13)
        if column == "hidden_units":
            ax.set_xticks([64, 128, 256], ["64", "128", "256"])
            ax.minorticks_off()
    axes[0].set_ylabel("mean CV log loss", fontsize=13)
    leg = axes[0].legend(frameon=False, fontsize=11, loc="upper left")
    for text in leg.get_texts():
        text.set_color(INK)
    fig.tight_layout()
    fig.savefig(OUT / "effect.png", transparent=True)
    plt.close(fig)


def roc_data(path):
    p = pd.read_parquet(path / "predictions.parquet")
    spell = p[p.kind == "spell"].confidence.to_numpy()
    back = p[p.kind == "backward"].confidence.to_numpy()
    thresholds = np.unique(np.concatenate([spell, back, [0, 1.01]]))[::-1]
    tpr = [(spell >= th).mean() for th in thresholds]
    fpr = [(back >= th).mean() for th in thresholds]
    return np.asarray(fpr), np.asarray(tpr)


def roc_png():
    fig, ax = plt.subplots(figsize=(5.2, 4.6), dpi=200)
    fig.patch.set_alpha(0)
    dark_axes(ax)
    ax.plot([0, 1], [0, 1], color=MUTED, lw=1, ls=":")
    for path, color, label in [
        (FOREST, TEAL, "Random forest  AUC 0.99"),
        (MLP, GOLD, "MLP  AUC 0.90"),
    ]:
        fpr, tpr = roc_data(path)
        ax.plot(
            fpr, tpr, color=color, lw=3, label=label, drawstyle="steps-post"
        )
    ax.set_xlabel("backward spells accepted", fontsize=13)
    ax.set_ylabel("real spells accepted", fontsize=13)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    leg = ax.legend(frameon=False, fontsize=11, loc="lower right")
    for text in leg.get_texts():
        text.set_color(INK)
    fig.tight_layout()
    fig.savefig(OUT / "roc.png", transparent=True)
    plt.close(fig)


def data_json(stream, gesture_at):
    metrics = pd.read_csv(MLP / "metrics.csv")
    curves = metrics[metrics.section == "curve"]
    rates = {
        name: grp.sort_values("threshold")[
            ["threshold", "value"]
        ].values.tolist()
        for name, grp in curves.groupby("name")
    }
    authors = table.groupby("author").size().to_dict()
    aucs = {}
    for family, path in [
        ("MLP", MLP),
        ("SVM", Path("reports/svm/training/svm-20261212-195143")),
        (
            "Logistic regression",
            Path("reports/logreg/training/logreg-20261212-204944"),
        ),
        ("Random forest", FOREST),
    ]:
        m = pd.read_csv(path / "metrics.csv")
        aucs[family] = float(
            m[
                (m.section == "measure") & (m.name == "rejection_auc")
            ].value.iloc[0]
        )
    data = {
        "rates": rates,
        "authors": authors,
        "rejectionAuc": aucs,
        "hero": {
            "confidence": float(hero_probs.max()),
            "backwardConfidence": float(hero_back.confidence),
            "backwardLabel": hero_back.predictedLabel,
            "ballHueDeg": hue * 360,
            "gestureReportedAt": gesture_at,
        },
        "gestures": len(table),
    }
    (OUT / "data.json").write_text(json.dumps(data, indent=1))
    print(
        json.dumps(
            {k: data[k] for k in ("authors", "rejectionAuc", "hero")}, indent=1
        )
    )


def paths_json():
    """The most typical real path of each spell, and the hero gesture."""
    out = {}
    for spell in SPELLS:
        rows = table[table.label == spell]
        vectors = np.vstack(rows.steps.to_numpy())
        best = rows.iloc[
            int(
                np.argmin(
                    np.linalg.norm(vectors - vectors.mean(axis=0), axis=1)
                )
            )
        ]
        _, x, y = view(best)
        out[spell] = np.c_[x, y].round(4).tolist()
    _, x, y = view(hero)
    out["hero"] = np.c_[x, y].round(4).tolist()
    (OUT / "paths.json").write_text(json.dumps(out))


if "--web" in sys.argv:
    # Website versions: sized for a 700 px column.
    pipeline_gif(web=True, name="pipeline-web.gif")
else:
    paths_json()
    hero_gif()
    stream, gesture_at = pipeline_gif()
    normalization_gif()
    confusion_png()
    effect_png()
    roc_png()
    data_json(stream, gesture_at)
