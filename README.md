# Magic Wand

A system that recognizes wand gestures from a camera and triggers an action, in
the style of the magic wands in the Harry Potter area of Universal Studios. It
is the term project for EECE5644 (Machine Learning and Pattern Recognition).

A user waves a wand (a brightly colored ping pong ball on a stick) in front of
a camera. The system tracks the ball, cuts its motion into gestures, classifies
each gesture as a spell, and performs the action for that spell.

The project is complete. The final report, slides and video are in
`submissions/` (see `submissions/README.md`).

## Results

Four classifier families were trained on 7,101 recorded gestures of 7 spells
(4 people) and tested once on a held-out 20%. Every test spell was also
played backward, as a motion that is not a spell.

| Model | Test accuracy | Rejection AUC | Results |
|---|---|---|---|
| MLP (runs in the live app) | 0.9944 | 0.903 | `results/mlp.md` |
| SVM | 0.9979 | 0.705 | `results/svm.md` |
| Logistic regression | 0.9972 | 0.758 | `results/logreg.md` |
| Random forest | 0.9979 | 0.995 | `results/forest.md` |

All four name spells almost perfectly; only the random forest's confidence
rejects backward spells. The MLP was searched and tested with seed 7536
(`experiments/mlp/protocol.md`), the others with seed 42.

## Running the applications

The project uses [uv](https://docs.astral.sh/uv/) for Python environments
and dependencies. From the repository root:

```text
uv sync                    # install everything (Python 3.11 or later)
uv run wand-collect serve  # data collection, http://127.0.0.1:8000/
uv run wand-infer serve    # the live app, http://127.0.0.1:8001/
uv run wand-train --help   # training: consolidate, explore, train
```

Open the address in a browser. The application listens only
on this computer by default. If no camera can be opened, it still starts,
without a live view. On macOS the terminal needs permission to use the
camera (System Settings, Privacy & Security, Camera).

Settings are in `config/`. To change them for this machine only, put
the changed keys in a `*.local.yaml` file beside the original (for example
`config/data-collection.local.yaml`), which is not committed. Options:

```text
uv run wand-collect serve --config <folder> --data-location <folder> \
  --dataset <name>
```

Recorded datasets are stored in `data/`, one folder for each dataset (in git,
without video clips). Training consolidates them into `training-data/`; see
`docs/data-handling.md`.

To check the code: `uv run ruff format --check`, `uv run ruff check` and
`uv run pytest`.

## Documentation

| Document | Content |
|---|---|
| `docs/architecture.md` | System overview, flows, subsystems, conventions |
| `docs/data-handling.md` | Dataset rules, layout, formats, operations |
| `docs/glossary.md` | Terms shared across the project |
| `docs/standards.md` | Workflow, tooling, formatting, documentation rules |
| `docs/notes.md` | Assumptions and constraints |
| `lib/docs/design.md` | Shared library design |
| `data-collection/docs/requirements.md` | Data collection requirements |
| `data-collection/docs/design.md` | Data collection design |
| `data-collection/docs/tasks.md` | Data collection work breakdown |
| `data-collection/docs/manual-tests.md` | Checklist for real-camera testing |
| `inference/docs/requirements.md` | Inference requirements |
| `inference/docs/design.md` | Inference design |
| `inference/docs/tasks.md` | Inference work breakdown |
| `inference/docs/manual-tests.md` | Checklist for real-camera testing |
| `training/docs/requirements.md` | Training requirements |
| `training/docs/design.md` | Training design |
| `training/docs/tasks.md` | Training work breakdown |
| `training/docs/family-*.md` | Design of each classifier family |
| `experiments/mlp/protocol.md` | How the final MLP was selected |
| `results/*.md` | Final results of each family |
| `reports/index.md` | Every exploration and training run |
| `submissions/README.md` | Report, slides, video, website page |

Start with `docs/architecture.md`.
