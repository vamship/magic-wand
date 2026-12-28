"""Make the data figures of the final report from the repository's data.

Run from the repository root:

    uv run python submissions/final-report/make_figures.py

Reads the training data (``training-data/``), the settings of one recorded
session (``data/``), the stored searches and training runs of the four
models (``reports/<family>/exploration/`` and ``reports/<family>/training/``)
and nothing else, and
writes PDF figures (and PNG copies for a quick look) into
``submissions/final-report/figures/``. Paths are drawn as the caster sees
them, mirrored like the app's live view; every number is computed from the
stored, unmirrored positions by the shared library.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")

import json  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, hsv_to_rgb  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from wand_core import normalize  # noqa: E402
from wand_core.casing import snake_keys  # noqa: E402
from wand_core.motion.segmenter import Segmenter  # noqa: E402
from wand_core.settings import MotionSettings  # noqa: E402
from wand_core.types import Gesture, TipDetection  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
TRAINING_DATA = ROOT / "training-data" / "gestures.parquet"
# The final model of each family, in the order of the report's table. The
# MLP is Vamshi's run with seed 7536 (``experiments/mlp/protocol.md`` in his
# repository); the other three use seed 42.
MODELS = {
    "MLP": ROOT / "reports/mlp/training/mlp-20261213-102720",
    "SVM": ROOT / "reports/svm/training/svm-20261212-195143",
    "Logistic regression": ROOT
    / "reports/logreg/training/logreg-20261212-204944",
    "Random forest": ROOT / "reports/forest/training/forest-20261212-205957",
}
MODEL_COLORS = ["#4C72B0", "#DD8452", "#8172B3", "#55A868"]
# The coarse and fine search of each family, and the hyperparameter drawn
# on the x axis of the search figure.
SEARCHES = {
    "MLP": (
        "mlp",
        ["20261213-101119-mlp-coarse", "20261213-101734-mlp-fine"],
        "learning_rate",
        "learning rate",
    ),
    "SVM": (
        "svm",
        ["20261212-194628-svm-coarse", "20261212-195047-svm-fine"],
        "gamma",
        "kernel width $\\gamma$",
    ),
    "Logistic regression": (
        "logreg",
        ["20261212-204926-logreg-coarse", "20261212-204937-logreg-fine"],
        "c",
        "$C$",
    ),
    "Random forest": (
        "forest",
        ["20261212-204947-forest-coarse", "20261212-205241-forest-fine"],
        "feature_fraction",
        "share of inputs per split",
    ),
}

SPELLS = [
    "alohomora",
    "aparecum",
    "expelliarmus",
    "herbivicus",
    "reparo",
    "revelio",
    "silencio",
]
# Dataset author names to the names used in the report.
AUTHORS = {
    "Mrunal": "Mrunal",
    "Yuqi Yan": "Yuqi",
    "vamship": "Vamshi",
    "wen": "Xiaowen",
}
SHORT = {spell: spell[:4] for spell in SPELLS}
TEXT_WIDTH = 6.5  # inches, the report's text width
SEED = 7

# Path colors run from green (start) to red (end), as in the app.
PATH_MAP = LinearSegmentedColormap.from_list(
    "path", ["#28a050", "#e0b020", "#e03030"]
)
AUTHOR_COLORS = ["#4C72B0", "#DD8452", "#55A868", "#8172B3"]
plt.rcParams.update(
    {
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,
    }
)


# --- Helpers ---------------------------------------------------------------


def save(figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUT / f"{name}.pdf")
    figure.savefig(OUT / f"{name}.png", dpi=160)
    plt.close(figure)
    print("wrote", name)


def view_xy(row) -> tuple[np.ndarray, np.ndarray]:
    """Positions in frame-heights as the caster sees them (mirrored)."""
    aspect = row.frameWidth / row.frameHeight
    x = (1.0 - np.asarray(row.rawX)) * aspect
    y = np.asarray(row.rawY)
    return x, y


def draw_path(axis, x, y, width=1.6, markers=True, alpha=1.0) -> None:
    """A path colored from start to end, start circle and end square."""
    points = np.column_stack([x, y])
    segments = np.stack([points[:-1], points[1:]], axis=1)
    lines = LineCollection(
        segments,
        cmap=PATH_MAP,
        norm=plt.Normalize(0, len(segments)),
        linewidth=width,
        alpha=alpha,
        capstyle="round",
    )
    lines.set_array(np.arange(len(segments)))
    axis.add_collection(lines)
    if markers:
        axis.plot(x[0], y[0], "o", ms=4, mfc="#28a050", mec="white", mew=0.6)
        axis.plot(
            x[-1], y[-1], "s", ms=3.6, mfc="#e03030", mec="white", mew=0.6
        )


def frame_box(axis, x, y, margin=0.12) -> None:
    """Square limits around the path; the vertical axis points down."""
    span = max(np.ptp(x), np.ptp(y), 0.05) * (1 + 2 * margin) / 2
    cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    axis.set_xlim(cx - span, cx + span)
    axis.set_ylim(cy + span, cy - span)
    axis.set_aspect("equal")


def bare(axis) -> None:
    axis.set_xticks([])
    axis.set_yticks([])
    for spine in axis.spines.values():
        spine.set_visible(False)


def load() -> pd.DataFrame:
    return pd.read_parquet(TRAINING_DATA)


# --- Figures ---------------------------------------------------------------


def spell_gallery(table: pd.DataFrame) -> None:
    """Real samples of every spell, one row per spell, and an overlay."""
    rng = np.random.default_rng(SEED)
    columns = 6
    figure, axes = plt.subplots(
        len(SPELLS),
        columns + 1,
        figsize=(TEXT_WIDTH, TEXT_WIDTH * len(SPELLS) / (columns + 1) * 0.92),
        gridspec_kw={"wspace": 0.06, "hspace": 0.08},
    )
    authors = list(AUTHORS)
    for row_number, spell in enumerate(SPELLS):
        rows = table[table.label == spell]
        for column in range(columns):
            author = authors[column % len(authors)]
            pool = rows[rows.author == author]
            sample = pool.iloc[rng.integers(len(pool))]
            axis = axes[row_number, column]
            x, y = view_xy(sample)
            draw_path(axis, x, y)
            frame_box(axis, x, y)
            bare(axis)
            axis.set_facecolor("#f7f7f7")
            if row_number == 0:
                axis.set_title(AUTHORS[author], fontsize=7, color="#555")
        axes[row_number, 0].set_ylabel(
            spell, rotation=0, ha="right", va="center", fontsize=8
        )
        axes[row_number, 0].yaxis.set_label_coords(-0.06, 0.5)

        # Overlay: 60 samples shifted to start at the same point.
        overlay = axes[row_number, columns]
        picks = rows.iloc[rng.choice(len(rows), 60, replace=False)]
        all_x, all_y = [], []
        for _, sample in picks.iterrows():
            x, y = view_xy(sample)
            x, y = x - x[0], y - y[0]
            draw_path(overlay, x, y, width=0.6, markers=False, alpha=0.35)
            all_x.append(x)
            all_y.append(y)
        overlay.plot(0, 0, "o", ms=4, mfc="#28a050", mec="white", mew=0.6)
        frame_box(overlay, np.concatenate(all_x), np.concatenate(all_y), 0.04)
        bare(overlay)
        overlay.set_facecolor("#eef3fa")
        if row_number == 0:
            overlay.set_title("60 overlaid", fontsize=7, color="#555")
    save(figure, "spell-gallery")


def pick_normalization_sample(table: pd.DataFrame):
    """A low-frame-rate gesture with one long gap, so the steps show."""
    best = None
    for _, row in table[table.label == "alohomora"].iterrows():
        times = np.asarray(row.rawTimeS)
        if not 18 <= len(times) <= 26:
            continue
        gaps = np.diff(times)
        score = gaps.max() / np.median(gaps)
        if best is None or score > best[0]:
            best = (score, row)
    return best[1]


def normalization(table: pd.DataFrame) -> None:
    """The four steps of normalization on one real gesture."""
    row = pick_normalization_sample(table)
    times = np.asarray(row.rawTimeS)
    x, y = view_xy(row)
    points = normalize.DEFAULT_POINTS
    moments = np.linspace(times[0], times[-1], points)
    rx, ry = np.interp(moments, times, x), np.interp(moments, times, y)
    sx, sy = rx - rx[0], ry - ry[0]
    # The library's normalizer, on the mirrored path, so the numbers match
    # the pictures (the stored data, and the classifier, are not mirrored).
    mirrored = 1.0 - np.asarray(row.rawX)
    vector = normalize.normalize(
        row.rawTimeS, mirrored, row.rawY, (row.frameWidth, row.frameHeight)
    )
    steps = vector[:-1].reshape(-1, 3)

    figure = plt.figure(figsize=(TEXT_WIDTH, 3.45))
    grid = figure.add_gridspec(
        2, 4, height_ratios=[1.0, 0.40], hspace=0.62, wspace=0.45
    )
    titles = [
        f"1. Recorded\n{len(times)} points, uneven times",
        f"2. Resampled\n{points} points, even times",
        "3. Shifted\nstarts at (0, 0)",
        f"4. Steps\n{points - 1} arrows",
    ]
    axes = [figure.add_subplot(grid[0, column]) for column in range(4)]
    colors = {"cmap": "viridis", "vmin": 0, "vmax": times[-1]}

    gap = int(np.argmax(np.diff(times)))
    axes[0].plot(x, y, color="#bbbbbb", lw=0.8, zorder=1)
    axes[0].plot(
        x[gap : gap + 2],
        y[gap : gap + 2],
        color="#d62728",
        lw=1.4,
        ls=(0, (2, 1.5)),
        zorder=2,
    )
    axes[0].scatter(
        x, y, c=times, s=16, zorder=3, edgecolor="white", lw=0.4, **colors
    )
    axes[0].text(
        0.97,
        0.03,
        f"gap:\n{np.diff(times)[gap] * 1000:.0f} ms",
        transform=axes[0].transAxes,
        ha="right",
        fontsize=6.3,
        color="#d62728",
    )

    axes[1].plot(x, y, color="#dddddd", lw=2.5, zorder=1)
    scatter = axes[1].scatter(rx, ry, c=moments, s=6, zorder=3, **colors)

    axes[2].axhline(0, color="#ccc", lw=0.6, zorder=0)
    axes[2].axvline(0, color="#ccc", lw=0.6, zorder=0)
    axes[2].plot(sx, sy, color="#888", lw=0.8)
    axes[2].scatter(sx, sy, c=moments, s=6, zorder=3, **colors)
    axes[2].plot(0, 0, "o", ms=5, mfc="none", mec="#d62728", mew=1.0)

    axes[3].quiver(
        sx[:-1],
        sy[:-1],
        np.diff(sx),
        np.diff(sy),
        color="#1f3b73",
        angles="xy",
        scale_units="xy",
        scale=1,
        width=0.011,
        headwidth=3.4,
        headlength=3.6,
        headaxislength=3.2,
    )

    for number, axis in enumerate(axes):
        axis.set_title(titles[number], fontsize=7.3, loc="left")
        if number < 2:
            frame_box(axis, x, y, 0.1)
            axis.set_xlabel("x (frame-heights)", fontsize=6.5)
            axis.set_ylabel("y (down)", fontsize=6.5, labelpad=1)
        else:
            frame_box(axis, sx, sy, 0.1)
            axis.set_xlabel("dx from start", fontsize=6.5)
            axis.set_ylabel("dy from start", fontsize=6.5, labelpad=1)
        axis.tick_params(labelsize=6)
    colorbar = figure.colorbar(
        scatter, ax=axes, fraction=0.012, pad=0.012, aspect=18, shrink=0.8
    )
    colorbar.set_label("time (s)", fontsize=6.5)
    colorbar.ax.tick_params(labelsize=6)

    strip = figure.add_subplot(grid[1, :])
    limit = np.abs(steps).max()
    image = strip.imshow(
        steps.T,
        aspect="auto",
        cmap="RdBu_r",
        vmin=-limit,
        vmax=limit,
        interpolation="nearest",
    )
    strip.set_yticks([0, 1, 2], ["dx", "dy", "magnitude"])
    strip.set_xticks([0, 15, 31, 47, 62], ["1", "16", "32", "48", "63"])
    strip.set_xlabel("step")
    strip.set_title(
        "5. The classifier's input: 63 steps x (dx, dy, magnitude) = 189 "
        f"numbers + the duration ({vector[-1]:.2f} s) = 190 numbers",
        fontsize=7.3,
        loc="left",
    )
    strip.spines[:].set_visible(False)
    colorbar = figure.colorbar(
        image, ax=strip, fraction=0.015, pad=0.015, aspect=8
    )
    colorbar.set_label("frame-heights", fontsize=6.5)
    colorbar.ax.tick_params(labelsize=6)
    save(figure, "normalization")
    print(
        "  normalization sample",
        row.sampleId,
        row.label,
        len(times),
        "positions",
    )


def typical(table: pd.DataFrame, spell: str):
    """The sample of a spell closest to the spell's mean normalized form."""
    rows = table[table.label == spell]
    vectors = np.vstack(rows.steps.to_numpy())
    distances = np.linalg.norm(vectors - vectors.mean(axis=0), axis=1)
    return rows.iloc[int(np.argmin(distances))]


def backward(table: pd.DataFrame) -> None:
    """A spell, the same spell drawn backward, and the spell it resembles."""
    pairs = [("revelio", "silencio"), ("silencio", "revelio")]
    figure, axes = plt.subplots(1, 6, figsize=(TEXT_WIDTH, 1.35))
    for number, (spell, other) in enumerate(pairs):
        x, y = view_xy(typical(table, spell))
        ox, oy = view_xy(typical(table, other))
        panels = [
            (x, y, f"{spell}"),
            (x[::-1], y[::-1], f"{spell}, backward"),
            (ox, oy, f"a real {other}"),
        ]
        for offset, (px, py, title) in enumerate(panels):
            axis = axes[number * 3 + offset]
            draw_path(axis, px, py)
            frame_box(axis, px, py)
            bare(axis)
            axis.set_facecolor("#f7f7f7" if offset != 1 else "#fdecec")
            axis.set_title(title, fontsize=7)
    save(figure, "backward-spells")


def confusion_axes(axis, matrix, labels, title, cmap, fontsize=6.5) -> None:
    shown = np.where(matrix > 0, matrix, np.nan)
    axis.imshow(shown, cmap=cmap, vmin=0, vmax=matrix.max())
    for (row, column), value in np.ndenumerate(matrix):
        if value:
            dark = value > matrix.max() * 0.55
            axis.text(
                column,
                row,
                str(value),
                ha="center",
                va="center",
                fontsize=fontsize,
                color="white" if dark else "black",
            )
    axis.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    axis.set_yticks(range(len(labels)), labels)
    axis.set_xticks(np.arange(-0.5, len(labels)), minor=True)
    axis.set_yticks(np.arange(-0.5, len(labels)), minor=True)
    axis.grid(which="minor", color="#e5e5e5", lw=0.5)
    axis.tick_params(which="minor", length=0)
    axis.spines[:].set_visible(False)
    axis.set_title(title)
    axis.set_xlabel("predicted spell")


def predictions(name: str) -> pd.DataFrame:
    return pd.read_parquet(MODELS[name] / "predictions.parquet")


def model_confusions() -> None:
    """Confusion matrices of the four models on the test spells, in a row."""
    figure, axes = plt.subplots(
        1, len(MODELS), figsize=(TEXT_WIDTH, 2.05), sharey=True
    )
    for axis, name in zip(axes, MODELS, strict=True):
        table = predictions(name)
        spells = table[table.kind == "spell"]
        matrix = (
            pd.crosstab(spells.correctLabel, spells.predictedLabel)
            .reindex(index=SPELLS, columns=SPELLS, fill_value=0)
            .to_numpy()
        )
        right = int(np.trace(matrix))
        confusion_axes(
            axis,
            matrix,
            [SHORT[spell] for spell in SPELLS],
            f"{name}\n{matrix.sum() - right} of {matrix.sum():,} wrong",
            "Blues",
            fontsize=4.6,
        )
        axis.tick_params(labelsize=6)
        axis.title.set_fontsize(7.5)
        axis.set_xlabel("")
    axes[0].set_ylabel("true spell")
    figure.supxlabel("predicted spell", fontsize=8, y=-0.02)
    figure.subplots_adjust(wspace=0.08)
    save(figure, "confusion-models")


def rejection_curves() -> None:
    """Backward spells accepted, and real spells recognized, by threshold."""
    thresholds = np.linspace(0.5, 0.999, 300)
    figure, (left, right) = plt.subplots(
        1, 2, figsize=(TEXT_WIDTH, 1.9), sharex=True
    )
    for name, color in zip(MODELS, MODEL_COLORS, strict=True):
        table = predictions(name)
        spells = table[table.kind == "spell"]
        backward = table[table.kind == "backward"]
        right_spell = spells.correctLabel == spells.predictedLabel
        recognized = [
            float(((spells.confidence >= t) & right_spell).mean())
            for t in thresholds
        ]
        accepted = [
            float((backward.confidence >= t).mean()) for t in thresholds
        ]
        left.plot(thresholds, recognized, color=color, lw=1.4, label=name)
        right.plot(thresholds, accepted, color=color, lw=1.4, label=name)
    left.set_title("Real spells recognized (higher is better)")
    right.set_title("Backward spells accepted (lower is better)")
    left.set_ylim(0.9, 1.002)
    right.set_ylim(0, 1.02)
    for axis in (left, right):
        axis.set_xlabel("confidence threshold")
        axis.grid(color="#eeeeee", lw=0.6)
    left.legend(loc="lower left", frameon=False)
    save(figure, "rejection-curves")


def search_results() -> None:
    """Mean cross-validation log loss of every candidate of every search."""
    figure, axes = plt.subplots(
        1, len(SEARCHES), figsize=(TEXT_WIDTH, 1.85), sharey=True
    )
    for axis, (name, color) in zip(axes, zip(SEARCHES, MODEL_COLORS)):
        family, runs, column, label = SEARCHES[name]
        best = None
        for stage, run in enumerate(runs):
            results = pd.read_csv(
                ROOT / "reports" / family / "exploration" / run / "results.csv"
            )
            means = results.groupby("candidate").agg(
                x=(column, "first"), loss=("log_loss", "mean")
            )
            axis.scatter(
                means.x,
                means.loss,
                s=11,
                lw=0.7,
                facecolor="none" if stage == 0 else color,
                edgecolor="#999999" if stage == 0 else color,
                alpha=0.9,
                label="coarse" if stage == 0 else "fine",
                zorder=2 + stage,
            )
            if stage == len(runs) - 1:
                best = means.loc[means.loss.idxmin()]
        axis.scatter(
            best.x,
            best.loss,
            marker="*",
            s=70,
            color="black",
            zorder=5,
            label="chosen",
        )
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        if family == "forest":
            ticks = [0.02, 0.05, 0.1, 0.2, 0.5]
            axis.set_xticks(ticks, [f"{tick:g}" for tick in ticks])
        axis.set_title(name)
        axis.set_xlabel(label, fontsize=6.8)
        axis.grid(color="#eeeeee", lw=0.6)
    axes[0].set_ylabel("mean CV log loss")
    axes[0].legend(loc="upper right", frameon=False, handletextpad=0.2)
    figure.subplots_adjust(wspace=0.12)
    save(figure, "search-results")


# A real alohomora from the MLP's test set (Mrunal, green ball).
PIPELINE_SAMPLE = "e220de40-4c24-4355-b189-a44fb060f103-0056"


def replay(row, session):
    """The recorded positions through the library's segmenter, with the
    wand held still for a moment before and after, as when recording."""
    motion = MotionSettings.model_validate(
        snake_keys(session["motionSettings"])
    )
    segmenter = Segmenter(motion, frame_size=(row.frameWidth, row.frameHeight))
    times = np.asarray(row.rawTimeS)
    xs, ys = np.asarray(row.rawX), np.asarray(row.rawY)
    step = 1 / session["camera"]["actual"]["fps"]
    before = np.arange(-0.6, 0, step)
    after = times[-1] + np.arange(step, 0.8, step)
    stream = (
        [(t, xs[0], ys[0]) for t in before]
        + list(zip(times, xs, ys, strict=True))
        + [(t, xs[-1], ys[-1]) for t in after]
    )
    rows, reported = [], None
    for t, x, y in stream:
        update = segmenter.update(
            TipDetection(
                timestamp_s=float(t),
                found=True,
                horizontal=float(x),
                vertical=float(y),
                radius=0.02,
            )
        )
        rows.append((t, update.speed, update.state.value))
        if isinstance(update.result, Gesture) and reported is None:
            reported = t
    return pd.DataFrame(rows, columns=["t", "speed", "state"]), motion


def pipeline_real(table: pd.DataFrame) -> None:
    """The five stages of live use, each showing what it produced for one
    real test gesture."""
    row = table[table.sampleId == PIPELINE_SAMPLE].iloc[0]
    path = next((ROOT / "data").glob(f"*/sessions/{row.sessionId}"))
    session = json.loads((path / "session.json").read_text())
    vision = session["visionSettings"]
    hue = vision["hueCenter"] * 2  # OpenCV hue is 0 to 180
    ball = hsv_to_rgb([hue / 360, 0.75, 0.85])
    stream, motion = replay(row, session)
    times = np.asarray(row.rawTimeS)
    x, y = view_xy(row)
    moments = np.linspace(times[0], times[-1], normalize.DEFAULT_POINTS)
    rx, ry = np.interp(moments, times, x), np.interp(moments, times, y)
    predictions_mlp = predictions("MLP")
    probabilities = np.asarray(
        predictions_mlp[
            (predictions_mlp.sampleId == PIPELINE_SAMPLE)
            & (predictions_mlp.kind == "spell")
        ]
        .iloc[0]
        .probabilities
    )

    figure = plt.figure(figsize=(TEXT_WIDTH, 1.75))
    widths = [0.95, 1.05, 0.95, 1.05, 0.75]
    gap = 0.62
    total = sum(widths) + gap * (len(widths) - 1)
    left, axes = 0.0, []
    for width in widths:
        axes.append(figure.add_axes([left / total, 0.05, width / total, 0.7]))
        left += width + gap
    titles = [
        "1 \u00b7 Vision",
        "2 \u00b7 Motion detection",
        "3 \u00b7 Gesture normalization",
        "4 \u00b7 Gesture classifier",
        "5 \u00b7 Action trigger",
    ]
    flows = [
        "tip position\n+ timestamp",
        "gesture\n(positions)",
        "fixed-length\nvectors",
        "spell\n+ conf",
    ]

    # 1. Vision: the ball's positions in the frame, found by color.
    axis = axes[0]
    aspect = row.frameWidth / row.frameHeight
    axis.add_patch(
        plt.Rectangle((0, 0), aspect, 1, fill=False, ec="#bbbbbb", lw=0.8)
    )
    axis.scatter(x, y, s=4, color=ball, zorder=3)
    axis.set_xlim(-0.02, aspect + 0.02)
    axis.set_ylim(1.02, -0.02)
    axis.set_aspect("equal")
    axis.text(
        aspect / 2,
        0.95,
        f"hue {hue}\u00b0 \u00b1 {vision['hueHalfWidth'] * 2}\u00b0",
        ha="center",
        fontsize=6,
        color="#555555",
    )
    bare(axis)

    # 2. Motion detection: speed against the session's thresholds.
    axis = axes[1]
    moving = stream[stream.state == "motion"]
    axis.axvspan(
        moving.t.iloc[0], moving.t.iloc[-1], color="#4C72B0", alpha=0.1, lw=0
    )
    axis.plot(stream.t, stream.speed, color="#4C72B0", lw=0.9)
    for value, label, color in [
        (motion.start_speed, "start", "#d62728"),
        (motion.end_speed, "end", "#2a9d4b"),
    ]:
        axis.axhline(value, color=color, lw=0.7, ls="--")
        axis.text(
            stream.t.iloc[0],
            value,
            f" {label}",
            va="bottom",
            fontsize=5.5,
            color=color,
        )
    axis.set_xlabel("time (s)", fontsize=6, labelpad=1)
    axis.set_yticks([])
    axis.tick_params(labelsize=5.5, length=2, pad=1)

    # 3. Normalization: 64 points equally spaced in time.
    axis = axes[2]
    axis.plot(x, y, color="#dddddd", lw=2.2, zorder=1)
    axis.scatter(rx, ry, c=moments, cmap="viridis", s=3, zorder=3)
    axis.plot(rx[0], ry[0], "o", ms=4, mfc="none", mec="#d62728", mew=0.8)
    frame_box(axis, x, y, 0.08)
    bare(axis)

    # 4. Classifier: the MLP's probabilities for this test gesture.
    axis = axes[3]
    order = np.arange(len(SPELLS))
    colors = [
        "#4C72B0" if p == probabilities.max() else "#c9d6ea"
        for p in probabilities
    ]
    axis.barh(order, np.ones(len(SPELLS)), color="#f2f2f2", height=0.7)
    axis.barh(order, probabilities, color=colors, height=0.7)
    for number, spell in enumerate(SPELLS):
        strong = probabilities[number] > 0.5
        axis.text(
            0.03,
            number,
            spell,
            va="center",
            fontsize=5.5,
            color="white" if strong else "#333333",
        )
    axis.set_yticks([])
    axis.invert_yaxis()
    axis.set_xlim(0, 1)
    axis.set_xticks([0, 0.5, 1], ["0", "0.5", "1"])
    axis.tick_params(labelsize=5.5, length=2, pad=1)
    best = int(np.argmax(probabilities))
    axis.text(
        probabilities[best] - 0.03,
        best,
        f"{probabilities[best]:.4f}",
        ha="right",
        va="center",
        fontsize=5.5,
        color="white",
    )

    # 5. Action: the confidence clears the threshold, so the effect plays.
    axis = axes[4]
    bare(axis)
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.add_patch(
        FancyBboxPatch(
            (0.06, 0.18),
            0.88,
            0.64,
            boxstyle="round,pad=0.02",
            fc="#eaf6ec",
            ec="#2a9d4b",
            lw=0.8,
        )
    )
    axis.text(
        0.5,
        0.6,
        SPELLS[best],
        ha="center",
        fontsize=7,
        weight="bold",
        color="#1a1a1a",
    )
    axis.text(
        0.5,
        0.35,
        "above the\nthreshold:\neffect plays",
        ha="center",
        va="center",
        fontsize=5.5,
        color="#333333",
    )

    for number, axis in enumerate(axes):
        box = axis.get_position()
        figure.text(
            (box.x0 + box.x1) / 2,
            0.86,
            titles[number],
            ha="center",
            fontsize=6.4,
            weight="bold",
        )
        if number < len(axes) - 1:
            start = box.x1 + 0.006
            end = axes[number + 1].get_position().x0 - 0.006
            figure.patches.append(
                FancyArrowPatch(
                    (start, 0.42),
                    (end, 0.42),
                    transform=figure.transFigure,
                    arrowstyle="-|>",
                    mutation_scale=7,
                    color="#777777",
                    lw=0.8,
                )
            )
            figure.text(
                (start + end) / 2,
                0.47,
                flows[number],
                ha="center",
                va="bottom",
                fontsize=5.2,
                color="#555555",
            )
    save(figure, "pipeline-real")


# --- Architecture diagrams, redrawn from docs/architecture.md ------------
# Every box, arrow and label is the document's own (sections 2.1, 2.2.1,
# 2.2.2 and 2.3). Colors follow the document too: the components that live
# in the shared library (section 2.4), the applications (section 3), what is
# outside the software (camera, user), and storage. Text is made smaller
# until it fits its box.

KINDS = {
    "library": ("#e7effa", "#3b6db3", "shared library"),
    "app": ("#e6f4ec", "#2a8f4e", "application"),
    "outside": ("#f2f2f4", "#8a8f98", "camera and user"),
    "store": ("#fff4e0", "#c98a1b", "storage"),
}
INK = "#1d2433"
WIRE = "#4a4f5c"


class Canvas:
    """A diagram on a 100-wide grid; ``height`` is in the same units."""

    def __init__(self, inches_high: float, height: float) -> None:
        self.figure, self.axis = plt.subplots(figsize=(TEXT_WIDTH, inches_high))
        self.figure.subplots_adjust(left=0, right=1, bottom=0, top=1)
        self.axis.set_xlim(0, 100)
        self.axis.set_ylim(0, height)
        bare(self.axis)
        self.axis.set_facecolor("none")
        self.renderer = self.figure.canvas.get_renderer()

    def text(self, x, y, value, width, height, size, ha="center", **style):
        style.setdefault("color", INK)
        style.setdefault("va", "center")
        label = self.axis.text(x, y, value, ha=ha, fontsize=size, **style)
        while size > 4:
            box = label.get_window_extent(self.renderer)
            (x0, y0), (x1, y1) = self.axis.transData.inverted().transform(
                [[box.x0, box.y0], [box.x1, box.y1]]
            )
            if x1 - x0 <= width and y1 - y0 <= height:
                break
            size -= 0.25
            label.set_fontsize(size)
        return label

    def panel(self, x, y, w, h, fill, edge, radius=1.0, lw=1.0, shadow=True):
        if shadow:
            self.axis.add_patch(
                FancyBboxPatch(
                    (x + 0.35, y - 0.5),
                    w,
                    h,
                    boxstyle=f"round,pad=0,rounding_size={radius}",
                    fc="#000000",
                    ec="none",
                    alpha=0.07,
                )
            )
        self.axis.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle=f"round,pad=0,rounding_size={radius}",
                fc=fill,
                ec=edge,
                lw=lw,
            )
        )

    def box(self, x, y, w, h, value, kind):
        fill, edge, _ = KINDS[kind]
        self.panel(x, y, w, h, fill, edge)
        self.text(
            x + w / 2,
            y + h / 2,
            value,
            w - 2.4,
            h - 1.6,
            7.6,
            weight="bold",
            linespacing=1.1,
        )

    def store(self, x, y, w, h, value):
        fill, edge, _ = KINDS["store"]
        cap = min(3.0, h * 0.3)
        self.axis.add_patch(
            FancyBboxPatch(
                (x + 0.35, y - 0.5),
                w,
                h,
                boxstyle="round,pad=0,rounding_size=1.5",
                fc="#000000",
                ec="none",
                alpha=0.07,
            )
        )
        self.axis.add_patch(
            plt.Rectangle((x, y + cap / 2), w, h - cap, fc=fill, ec="none")
        )
        for side in (x, x + w):
            self.axis.plot(
                [side, side],
                [y + cap / 2, y + h - cap / 2],
                color=edge,
                lw=1.0,
            )
        bottom = matplotlib.patches.Arc(
            (x + w / 2, y + cap / 2),
            w,
            cap,
            theta1=180,
            theta2=360,
            color=edge,
            lw=1.0,
        )
        self.axis.add_patch(
            matplotlib.patches.Ellipse(
                (x + w / 2, y + cap / 2), w, cap, fc=fill, ec="none"
            )
        )
        self.axis.add_patch(bottom)
        self.axis.add_patch(
            matplotlib.patches.Ellipse(
                (x + w / 2, y + h - cap / 2),
                w,
                cap,
                fc="#fde9c4",
                ec=edge,
                lw=1.0,
            )
        )
        self.text(
            x + w / 2,
            y + (h - cap) / 2,
            value,
            w - 2.4,
            h - 2 * cap,
            7.6,
            weight="bold",
        )

    def arrow(self, start, end, both=False):
        self.axis.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="<|-|>" if both else "-|>",
                mutation_scale=10,
                color=WIRE,
                lw=1.2,
                shrinkA=0,
                shrinkB=0,
                zorder=1,
            )
        )

    def tag(self, x, y, value, width, height, size=6.2, ha="center"):
        """An arrow's label, on a small white tag."""
        label = self.text(
            x,
            y,
            value,
            width,
            height,
            size,
            ha=ha,
            color="#3a3f4b",
            linespacing=1.05,
            zorder=3,
        )
        label.set_bbox(
            {
                "boxstyle": "round,pad=0.28,rounding_size=0.5",
                "fc": "white",
                "ec": "#cfd3da",
                "lw": 0.6,
            }
        )
        return label

    def legend(self, y, kinds, x=1.5):
        for kind in kinds:
            fill, edge, name = KINDS[kind]
            self.axis.add_patch(
                FancyBboxPatch(
                    (x, y - 1.1),
                    3,
                    2.2,
                    boxstyle="round,pad=0,rounding_size=0.5",
                    fc=fill,
                    ec=edge,
                    lw=0.9,
                )
            )
            label = self.text(
                x + 4, y, name, 20, 2.5, 6.2, ha="left", color="#555b66"
            )
            box = label.get_window_extent(self.renderer)
            right = self.axis.transData.inverted().transform(
                [[box.x1, box.y1]]
            )[0][0]
            x = right + 3.5


def arch_inference() -> None:
    """Section 2.1: the inference flow."""
    c = Canvas(2.05, 36)
    top, bottom, h = 23.5, 7, 9.5
    c.box(2, top, 15, h, "Camera", "outside")
    c.box(32, top, 15, h, "Vision", "library")
    c.box(67, top, 20, h, "Motion\ndetection", "library")
    c.box(67, bottom, 20, h, "Gesture\nnormalization", "library")
    c.box(32, bottom, 17, h, "Gesture\nclassifier", "library")
    c.box(2, bottom, 15, h, "Action\ntrigger", "app")
    mid_top, mid_bottom = top + h / 2, bottom + h / 2
    c.arrow((17, mid_top), (32, mid_top))
    c.tag(24.5, mid_top, "frame", 12, 3)
    c.arrow((47, mid_top), (67, mid_top))
    c.tag(57, mid_top, "tip position\n+ timestamp", 17, 5)
    c.arrow((77, top), (77, bottom + h))
    c.tag(77, (top + bottom + h) / 2, "gesture (positions)", 22, 3)
    c.arrow((67, mid_bottom), (49, mid_bottom))
    c.tag(58, mid_bottom, "fixed-length\nvectors", 15, 5)
    c.arrow((32, mid_bottom), (17, mid_bottom))
    c.tag(24.5, mid_bottom, "spell\n+ conf", 12, 5)
    c.legend(2.2, ["outside", "library", "app"])
    save(c.figure, "arch-inference")


def arch_collection() -> None:
    """Sections 2.2.1 (calibration) and 2.2.2 (recording)."""
    c = Canvas(3.71, 66.8)
    # (a) Calibration: four steps in a line, as the document draws them.
    c.text(1, 64.3, "(a) Calibration", 30, 3, 7.8, ha="left", weight="bold")
    steps = [
        ("Pick camera", ""),
        ("Color calibration", "click the tip in\na frozen frame"),
        (
            "Motion tuning",
            "watch live motion\ndetection, adjust\nthe thresholds",
        ),
        ("Start session", "settings are\nlocked and\nrecorded"),
    ]
    for number, (title, detail) in enumerate(steps):
        x = 1.5 + number * 25
        fill, edge, _ = KINDS["app"]
        c.panel(x, 54.8, 21, 6.5, fill, edge, radius=3.2)
        c.text(x + 10.5, 58.05, title, 18.5, 4.5, 7.2, weight="bold")
        if detail:
            # Right under its step, as in the document.
            c.text(
                x + 10.5,
                53.8,
                detail,
                21,
                8,
                6.2,
                va="top",
                color="#555b66",
                linespacing=1.1,
            )
        if number < len(steps) - 1:
            c.arrow((x + 21, 58.05), (x + 25, 58.05))
    # (b) Recording.
    c.text(1, 44.5, "(b) Recording", 30, 3, 7.8, ha="left", weight="bold")
    row, h = 32.5, 8.5
    c.box(2, row, 15, h, "Camera", "outside")
    c.box(32, row, 15, h, "Vision", "library")
    c.box(62, row, 20, h, "Motion\ndetection", "library")
    c.arrow((17, row + h / 2), (32, row + h / 2))
    c.tag(24.5, row + h / 2, "frame", 12, 3)
    c.arrow((47, row + h / 2), (62, row + h / 2))
    c.tag(54.5, row + h / 2, "tip position\n+ timestamp", 14, 5)
    collect = 17.5
    c.box(59.5, collect, 25, h, "Data collection", "app")
    c.arrow((72, row), (72, collect + h))
    c.tag(72, (row + collect + h) / 2, "gesture (positions)", 22, 3)
    c.box(13, collect, 15, h, "User", "outside")
    c.arrow((28, collect + h / 2), (59.5, collect + h / 2), both=True)
    c.tag(43.75, collect + h / 2, "label, accept or reject", 27, 3)
    c.store(62, 0.8, 20, 9.5, "Dataset (disk)")
    c.arrow((72, collect), (72, 10.3))
    c.tag(72, 13.9, "sample: positions + label + status", 34, 3)
    c.legend(44.5, ["outside", "library", "app", "store"], x=30)
    save(c.figure, "arch-collection")


def arch_training() -> None:
    """Section 2.3: the three functions of training."""
    blocks = [
        (
            "CONSOLIDATE",
            [
                ("In", "datasets (data/<name>/, in git)"),
                (
                    "Out",
                    "training data (one table, raw + normalized gestures, "
                    "in git)",
                ),
            ],
        ),
        (
            "EXPLORE",
            [
                ("In", "training set, experiment definition"),
                (
                    "Does",
                    "k-fold (or similar) validation of every "
                    "hyperparameter candidate, on the training set only",
                ),
                ("Out", "ranked hyperparameter candidates (report, results)"),
            ],
        ),
        (
            "TRAIN AND EVALUATE",
            [
                (
                    "In",
                    "training set, test set, the chosen hyperparameter "
                    "candidate",
                ),
                (
                    "Does",
                    "train on the whole training set; evaluate on the test set",
                ),
                ("Out", "classifier (in git), metrics, report"),
            ],
        ),
    ]
    gaps = ["split: training set | test set", "test set: not touched so far"]
    line, head, gap = 3.6, 5.2, 7.5
    heights = [head + len(rows) * line + 1.6 for _, rows in blocks]
    total = sum(heights) + gap * (len(blocks) - 1) + 1.5
    c = Canvas(3.05, total)
    fill, edge, _ = KINDS["app"]
    y = total - 0.6
    for number, ((title, rows), h) in enumerate(zip(blocks, heights)):
        y -= h
        c.panel(1, y, 98, h, "#ffffff", "#3b6db3", radius=1.2)
        # Header band with a numbered badge.
        c.axis.add_patch(
            FancyBboxPatch(
                (1, y + h - head),
                98,
                head,
                boxstyle="round,pad=0,rounding_size=1.2",
                fc="#e7effa",
                ec="none",
            )
        )
        c.axis.add_patch(
            plt.Rectangle(
                (1.1, y + h - head), 97.8, 1.3, fc="#e7effa", ec="none"
            )
        )
        # The card's border again, over the band.
        c.axis.add_patch(
            FancyBboxPatch(
                (1, y),
                98,
                h,
                boxstyle="round,pad=0,rounding_size=1.2",
                fc="none",
                ec="#3b6db3",
                lw=1.0,
            )
        )
        c.axis.add_patch(
            matplotlib.patches.Circle(
                (4.2, y + h - head / 2), 1.7, fc="#3b6db3", ec="none"
            )
        )
        c.text(
            4.2,
            y + h - head / 2,
            str(number + 1),
            3,
            3,
            7,
            weight="bold",
            color="white",
        )
        c.text(
            7.2,
            y + h - head / 2,
            title,
            60,
            4,
            7.8,
            ha="left",
            weight="bold",
            color="#1f3b73",
        )
        for k, (key, value) in enumerate(rows):
            row_y = y + h - head - 1.0 - line * (k + 0.5)
            c.text(
                4.2,
                row_y,
                key,
                6,
                line,
                6.6,
                ha="left",
                weight="bold",
                color="#3b6db3",
            )
            c.text(12, row_y, value, 85, line, 6.6, ha="left")
        if number < len(gaps):
            c.arrow((50, y), (50, y - gap))
            c.tag(50, y - gap / 2, gaps[number], 40, 3.2)
            y -= gap
    save(c.figure, "arch-training")


def main() -> None:
    table = load()
    arch_inference()
    arch_collection()
    arch_training()
    spell_gallery(table)
    pipeline_real(table)
    normalization(table)
    backward(table)
    search_results()
    model_confusions()
    rejection_curves()


if __name__ == "__main__":
    main()
