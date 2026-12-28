# Training Subsystem - Tasks

> **Version** 6 | **Updated** 2026-12-27 | **Draft**

## 1. Overview

This document breaks the training subsystem into tasks. Each task has a title,
a description, acceptance criteria and implementation notes, and it gives its
type, its dependencies, and the requirements and design sections it
implements. A task is written so that someone who has not seen the rest of the
project can implement it from the task text, going to the referenced documents
for exact definitions.

After reading it you will know what has to be built, how each piece is judged
to be done, the order in which the pieces depend on each other, and where each
piece is specified. Section 4 shows that every part of the approved design is
covered by at least one task.

The work covers the shared library's normalizer and classifier loading
(`wand-core`), and the training tool (`wand-train`). The tasks for the dataset
layout and the dataset discovery that training needs are in
`data-collection/docs/tasks.md` (DC-F3 and DC-L12).

**Families are tasked one at a time.** The classifier families are open
(`docs/architecture.md`, section 3.2). The framework tasks (groups L and A)
build the framework and test it with a fake family. Before a real family is
implemented, it needs a design document of its own
(`training/docs/design.md`, section 14), and then tasks for its trainer, its
classifier and its experiment definitions. The MLP is designed and tasked
(group M, section 10), and so is the support vector machine (group K, for
kernel machines, section 11; the letter S is the spike group), and so is
logistic regression (group G, section 12) and the random forest (group R,
section 13). Naive Bayes is not yet. At least one real family is needed
before exploration and training can be run on real
data (TR-V2).

## 2. How to use this document

### 2.1 Task format

Tasks follow the format in `docs/standards.md` section 1.1. Each task here
has a type, status, dependencies, requirements, design references, a
description, acceptance criteria and implementation notes. The description and
the acceptance criteria are binding; the implementation notes are suggestions.

- The **ID** of every task here starts with the component code `TR`
  (training), which makes it unique across the repository
  (`docs/standards.md` section 1.1).
- The **branch** of a task is named from its type, ID and title
  (`docs/standards.md` section 1.2). Task TR-L1, "Normalizer", of type `feat`
  is developed on `feat/tr-l1-normalizer`.
- The **definition of done** (`docs/standards.md` section 1.4) applies to every
  task.
- Each task is written with enough information for an independent agent to
  implement it successfully, using only the task and the documents it
  references (`docs/standards.md` section 1.1).
- Tasks with no dependency between them can be done in parallel.

### 2.2 References

Short names are used for documents:

- **Req**: `training/docs/requirements.md`
- **TD**: `training/docs/design.md`
- **Fam**: `training/docs/family-mlp.md`
- **Svm**: `training/docs/family-svm.md`
- **Lr**: `training/docs/family-logreg.md`
- **Rf**: `training/docs/family-forest.md`
- **Lib**: `lib/docs/design.md`
- **DH**: `docs/data-handling.md`
- **Arch**: `docs/architecture.md`

### 2.3 Technology and layout (suggested)

- Python 3.11 or later, managed with uv; packages in a `src` layout.
- The shared library `wand-core` (imported as `wand_core`, under `lib/src`)
  gets the normalizer and classifier loading. It already uses `numpy`.
- The training tool `wand-train` (imported as `wand_train`, under
  `training/src`) is a new workspace member. It uses `numpy`, `pandas`,
  `pyarrow` (parquet), `scikit-learn` (metrics and splitting helpers),
  `matplotlib` (figures, with the non-interactive `Agg` backend) and
  `pyyaml`. Each task adds the dependencies it uses.
- Suggested module layout:

```text
lib/src/wand_core/
  normalize.py                       (the normalizer)
  classifiers/  base.py  registry.py  files.py

experiments/<family>/<name>.json   (experiment definitions)

training/
  CLAUDE.md
  src/wand_train/
    cli.py  definitions.py  evaluate.py  models.py
    data/       builder.py  format.py  gestureset.py
    trainers/   base.py  metrics.py  registry.py  fake.py
    explore/    enumerate.py  comparator.py  explorer.py  runs.py
    reports/    exploration.py  training.py  figures.py  index.py
  tests/
```

### 2.4 Names used across tasks

Tasks use these names so independently built parts fit together. In Python the
fields are snake case; in JSON and YAML they are camel case
(`docs/standards.md`).

- **Normalized gesture**: a one-dimensional array of floats: the
  `(dx, dy, magnitude)` of each of the 63 steps in order, then the duration in
  seconds. It has 190 numbers (`Arch` 4.3, `TD` 5.1).
- **Prediction**: `label` (a label id), `confidence` (the probability of that
  label) and `probabilities` (an array with one probability per label, in the
  classifier's label order).
- **Training data**: the files in `training-data/` (`TD` 5.2): the table
  `gestures.parquet` and the description `gestures.json`.
- **Gesture set**: a view of rows of the training data (`TD` 5.3).
- **Metrics**: a dictionary of named numbers. The standard names are
  `accuracy`, `macro_f1`, `log_loss`, `time_per_gesture_ms` and
  `train_seconds` (`camelCase` in files: `macroF1`, `logLoss`,
  `timePerGestureMs`, `trainSeconds`).
- **Hyperparameter candidate**: a dictionary from hyperparameter name to
  value. Candidates are numbered from 1 in their enumeration order.
- **Candidate result**: a candidate with its metrics on each fold and the
  mean and standard deviation of each metric over the folds.
- **Run id** of an exploration: `<yyyymmdd-HHMMSS>-<definition name>`.
  **Model id**: `<family>-<yyyymmdd-HHMMSS>`.

## 3. Summary

| ID | Task | Status |
|---|---|---|
| TR-D1 | Requirements | Completed |
| TR-D2 | Design | Completed |
| TR-D3 | Task list | In progress |
| TR-D4 | MLP family design | Completed |
| TR-D5 | SVM family design | Completed |
| TR-D6 | Logistic regression family design | Completed |
| TR-D7 | Random forest family design | Completed |
| TR-F1 | Training package and tooling | Completed |
| TR-L1 | Normalizer | Completed |
| TR-L2 | Classifier loading | Completed |
| TR-A1 | Training data builder | Completed |
| TR-A2 | Gesture sets | Completed |
| TR-A3 | Trainer base and metrics | Completed |
| TR-A4 | Experiment definitions | Completed |
| TR-A5 | Explorer | Completed |
| TR-A6 | Stored explorations | Completed |
| TR-A7 | Evaluator | Completed |
| TR-A8 | Final training and models | Completed |
| TR-A9 | Reporter | Completed |
| TR-V1 | End-to-end test | Completed |
| TR-M1 | MLP classifier | Completed |
| TR-M2 | MLP trainer | Completed |
| TR-M3 | MLP experiment definitions | Completed |
| TR-K1 | SVM classifier | Completed |
| TR-K2 | SVM trainer | Completed |
| TR-K3 | SVM experiment definitions | Completed |
| TR-G1 | Logistic regression classifier | Completed |
| TR-G2 | Logistic regression trainer | Completed |
| TR-G3 | Logistic regression experiment definitions | Completed |
| TR-R1 | Random forest classifier | Completed |
| TR-R2 | Random forest trainer | Completed |
| TR-R3 | Random forest experiment definitions | Completed |
| TR-V2 | Real datasets | Completed |

Dependencies, in the order work can start:

```text
 DC-L12 (dataset discovery)       DC-F3 (data layout, after DC-A18)
 TR-F1 ----+-------------------+---- TR-A4
 TR-L1 ----+--- TR-L2          |
           |                   v
           +-----------> TR-A1 --> TR-A2 --> TR-A3 --+--> TR-A5 --> TR-A6
                                              |      |        |
                                              |      +--> TR-A7
                                              v               v
                                          TR-A8 <-------------+
                                              v
                                          TR-A9 --> TR-V1 --> TR-V2
                                                            ^
 TR-L2 --> TR-M1 --> TR-M2 --> TR-M3 -----------------------+
   |                   ^         ^                          |
   |                 TR-A3    TR-A5, TR-A6                  |
   |                   v         v                          |
   +-----> TR-K1 --> TR-K2 --> TR-K3 -----------------------+
   |                                                        |
   +-----> TR-G1 --> TR-G2 --> TR-G3 -----------------------+
   |                                                        |
   +-----> TR-R1 --> TR-R2 --> TR-R3 -----------------------+
```

## 4. Coverage of the design

Every part of the approved design is assigned to at least one task.

| TD section | Tasks |
|---|---|
| 2 Components | TR-A1 to TR-A9 |
| 3 Classes | TR-A2, TR-A3, TR-A5, TR-A7, TR-L2 |
| 4 System flow | TR-A6, TR-A8, TR-V1 |
| 5.1 Normalization | TR-L1 |
| 5.2 Format | TR-A1 |
| 5.3 Access and splitting | TR-A2 |
| 6 Trainers | TR-A3, TR-M2, TR-K2, TR-G2, TR-R2 |
| 7 Experiment definitions | TR-A4 |
| 8 Explorer | TR-A5, TR-A6 |
| 9 Final training and evaluation | TR-A7, TR-A8 |
| 10 Reports and models | TR-A8, TR-A9 |
| 11 Commands | TR-A1, TR-A6, TR-A8, TR-A9 |
| 12 Testing | each task, TR-V1 |
| 14 To Do (family designs) | TR-D4 to TR-D7, family tasks |

| Fam section | Tasks |
|---|---|
| 2 Components | TR-M1 to TR-M3 |
| 3 The model | TR-M2 |
| 4 Training | TR-M2 |
| 5 Cost of an exploration | TR-V2 |
| 6 Experiment definitions | TR-M3 |
| 7 Saved model | TR-M1, TR-M2 |
| 9 Testing | each task |

| Svm section | Tasks |
|---|---|
| 2 Components | TR-K1 to TR-K3 |
| 3 The model | TR-K1, TR-K2 |
| 4 Training | TR-K2 |
| 5 Cost of an exploration | TR-V2 |
| 6 Experiment definitions | TR-K3 |
| 7 Saved model | TR-K1, TR-K2 |
| 9 Testing | each task |

| Lr section | Tasks |
|---|---|
| 2 Components | TR-G1 to TR-G3 |
| 3 The model | TR-G1, TR-G2 |
| 4 Training | TR-G2 |
| 5 Cost of an exploration | TR-V2 |
| 6 Experiment definitions | TR-G3 |
| 7 Saved model | TR-G1, TR-G2 |
| 9 Testing | each task |

| Rf section | Tasks |
|---|---|
| 2 Components | TR-R1 to TR-R3 |
| 3 The model | TR-R1, TR-R2 |
| 4 Training | TR-R2 |
| 5 Cost of an exploration | TR-V2 |
| 6 Experiment definitions | TR-R3 |
| 7 Saved model | TR-R1, TR-R2 |
| 9 Testing | each task |

| Requirement | Tasks |
|---|---|
| R1 Training data | TR-L1, TR-A1 |
| R2 Access | TR-A2 |
| R3 Trainers | TR-A3, TR-L2, family classifiers and trainers |
| R4 Experiment definitions | TR-A4, family definition tasks |
| R5 Exploration | TR-A5, TR-A6 |
| R6 Training and evaluation | TR-A7, TR-A8 |
| R7 Reports and models | TR-A8, TR-A9 |
| N1 to N6 | TR-A1 to TR-A9, TR-V1 |

## 5. Documentation tasks

### TR-D1 Requirements

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/requirements.md`.

### TR-D2 Design

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/design.md`.

### TR-D3 Task list

- **Type**: docs
- **Status**: In progress
- **Description**: This document. Family designs and the tasks for the
  families are added later, as described in section 1.

### TR-D4 MLP family design

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/family-mlp.md`, the design of the MLP
  family, and its tasks in section 10 of this document.

### TR-D5 SVM family design

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/family-svm.md`, the design of the SVM
  family, and its tasks in section 11 of this document.

### TR-D6 Logistic regression family design

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/family-logreg.md`, the design of the
  logistic regression family, and its tasks in section 12 of this document.

### TR-D7 Random forest family design

- **Type**: docs
- **Status**: Completed
- **Description**: `training/docs/family-forest.md`, the design of the
  random forest family, and its tasks in section 13 of this document.

## 6. Foundation tasks

### TR-F1 Training package and tooling

- **Type**: chore
- **Status**: Completed
- **Depends on**: none
- **Requirements**: N5
- **Design**: TD 11; Arch 6; `docs/standards.md` 2

**Description.** Create the training package so every later task starts from a
working, linted, tested workspace. `training` becomes a member of the uv
workspace with the package name `wand-train`, the import name `wand_train` and
the command `wand-train`. The command prints usage and has the sub-commands of
`TD` 11 (`training-data`, `explore`, `show`, `train`, `index`) as shells that
print "not implemented yet" and exit with status 2. The component also gets its
own instructions file.

**Acceptance criteria.**

- [x] `uv sync` succeeds, and `uv.lock` is up to date and committed.
- [x] The root `pyproject.toml` lists `training` as a workspace member, adds
      `wand_train` to the first-party packages of the import sorting rule and
      `training/tests` to the test paths.
- [x] `training/pyproject.toml` declares `requires-python` as 3.11 or later and
      depends on `wand-core` through the workspace.
- [x] `uv run wand-train --help` lists the five sub-commands; each one's
      `--help` works.
- [x] `uv run pytest`, `uv run ruff format --check` and `uv run ruff check`
      pass, with at least one placeholder test in `training/tests`.
- [x] `training/CLAUDE.md` exists. Like the other components' instructions
      files, it states the role, the task and the process, and points to
      `training/docs/` and the root documents.
- [x] The folder `experiments/` exists at the repository root and is tracked
      in git (add a `.gitkeep`).

**Implementation notes.**

- Declare only the dependencies you use now; later tasks add their own.
- Use `argparse` with sub-parsers in `cli.py`; `main()` is the entry point in
  `[project.scripts]`.
- Model `training/CLAUDE.md` on `data-collection/CLAUDE.md`.

## 7. Shared library tasks

### TR-L1 Normalizer

- **Type**: feat
- **Status**: Completed
- **Depends on**: none
- **Requirements**: R1.2, N6
- **Design**: Lib 10; Arch 4.3; TD 5.1

**Description.** Implement gesture normalization in `wand-core` as specified
in `Arch` 4.3 and `Lib` 10. Input: the positions of one gesture (`time_s`,
`horizontal` and `vertical` as fractions of the frame, with `time_s` from the
first position) and the frame size in pixels. Output: the normalized gesture
(section 2.4). Steps:

1. Scale the horizontal positions by the frame's aspect ratio (width divided
   by height), so both axes are in frame-heights.
2. Choose 64 moments at equal time intervals from the first time to the last
   (the `k`-th is `k * duration / 63`, `k` from 0 to 63) and read the position
   at each by linear interpolation.
3. Subtract the first point from every point.
4. For each pair of consecutive points compute `dx`, `dy` and
   `magnitude = sqrt(dx**2 + dy**2)`.
5. Output the 63 `(dx, dy, magnitude)` triples in order, then the duration in
   seconds (the last time minus the first).

The number of points is a parameter with the default 64 (so tests can use
fewer), recorded with the result's metadata. The module also exposes
`NORMALIZATION_VERSION = 1` and the settings `points`. A batch function
normalizes many gestures. The old vector builder (`DC-L4`) is removed.

**Acceptance criteria.**

- [x] For 5 points, the gesture of the worked example in `Arch` 4.3 (positions
      `(0.30, 0.50)`, `(0.34, 0.44)`, `(0.40, 0.38)`, `(0.52, 0.30)`,
      `(0.54, 0.30)`, `(0.60, 0.38)`, `(0.62, 0.46)` at times 0, 0.10, 0.20,
      0.45, 0.50, 0.80, 1.00 seconds, with a square frame so no scaling) gives
      the steps and the duration of that example, to 3 decimals.
- [x] With the default settings, any gesture of at least 2 positions gives 190
      numbers.
- [x] The same shape drawn in 1 second and in 2 seconds gives identical steps
      and durations 1.0 and 2.0.
- [x] The same shape drawn in another part of the frame gives identical
      results.
- [x] A gesture recorded with fewer frames, or with a dropped frame, gives the
      same number of points, and the same steps up to the interpolation error
      on a smooth path.
- [x] The same positions at two frame sizes with the same aspect ratio give
      identical results; at a different aspect ratio the horizontal values are
      scaled.
- [x] Fewer than 2 positions, a duration of zero or less, and mismatched array
      lengths are rejected with a clear error. Positions with equal timestamps
      are merged (their average is used) before interpolation.
- [x] Normalizing a batch gives the same result as normalizing one by one.
- [x] The vector builder module, its tests and its exports are removed, and
      nothing else in the repository imports it.

**Implementation notes.** `wand_core/normalize.py`; use `numpy.interp`. Delete
`wand_core/motion/vectors.py` and `lib/tests/test_vectors.py`, and update
`__init__` exports. Add a note to DC-L4 in `data-collection/docs/tasks.md`
that TR-L1 supersedes it. Return a small result object or a plain array plus
the settings, as you prefer, but keep the batch function's output a 2-D array
with one row per gesture.

### TR-L2 Classifier loading

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-L1
- **Requirements**: R3.5, R6.8, N6
- **Design**: Lib 13; Arch 4.4; TD 10.2

**Description.** Implement the classifier interface of `Lib` 13 in `wand-core`.
A classifier is a folder with a `classifier.json` file and the model in the
family's own form. The library only loads and predicts; training and saving
belong to the training tool.

- `load(folder)` reads `classifier.json` and returns a classifier of the right
  family. `classifier.json` has `formatVersion` (1), `family`, `labels` (label
  ids in the order of the probabilities), `normalization` (`points` and
  `version`), and may have more fields, which are ignored. Loading rejects an
  unknown format version, and rejects a classifier whose normalization points
  or version differ from the library's, each with a clear error.
- A classifier predicts from normalized gestures (section 2.4): one gesture or
  a batch, returning Predictions (section 2.4). The probabilities sum to 1.
- A **registry** maps a family name to a function that loads that family's
  model from a folder. A family's task registers its loader. An unknown family
  is a clear error. A loader may need an optional dependency; if it is
  missing, loading fails with a message that names what to install.

**Acceptance criteria.**

- [x] With a fake family registered by the test, a folder with a valid
      `classifier.json` loads, and `predict` returns Predictions whose
      probabilities sum to 1, whose label is the most probable one, and whose
      confidence is its probability.
- [x] Batch and single predictions agree.
- [x] An unknown `formatVersion`, a different normalization `points` or
      `version`, an unknown family and a missing `classifier.json` are each
      rejected with a distinct, clear error.
- [x] A loader that raises an import error for an optional dependency results
      in an error that names the dependency.
- [x] Extra fields in `classifier.json` are ignored.
- [x] Nothing in the library imports `wand_train`, and loading needs no
      training code.

**Implementation notes.** `wand_core/classifiers/base.py` (the interface),
`registry.py`, `files.py` (reading `classifier.json`). The fake family used in
tests can predict from a stored array of class means. Keep the heavy imports
inside the family loaders.

## 8. Application tasks

### TR-A1 Training data builder

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-F1, TR-L1, DC-L12
- **Requirements**: R1, N1, N4, N5
- **Design**: TD 5.1, 5.2, 11; DH 3, 3.1, 5

**Description.** Build the training data from datasets and provide the three
`training-data` commands.

- `wand-train training-data build [dataset...] [--output <folder>]` reads the
  named datasets, or every dataset in the data location (`data/`) when none are
  named (using the dataset discovery of DC-L12). It keeps the accepted
  samples, normalizes each gesture with the library's normalizer, and writes
  `gestures.parquet` and `gestures.json` to `training-data/` (or the output
  folder), as in `TD` 5.2: the columns and their meaning, and the JSON fields
  `formatVersion` (1), `builtAt`, `datasets`, `sourceCommit`, `sessionIds`,
  `sampleCount`, `fingerprint` and `normalization`.
- Rows are ordered by session id and then sample id, and the parquet content
  does not depend on the order the datasets were given. `steps` holds the 189
  numbers of the normalized gesture without the duration, and `durationS`
  holds the duration. The raw positions are stored as they are in the dataset
  (the horizontal and vertical fractions, as lists), with the frame size.
- The **fingerprint** is the hex SHA-256 of the text made by sorting the
  samples by sample id and writing one line `<sampleId>\t<label>\t<status>\n`
  for each.
- A session that appears in more than one dataset is used once; if its copies
  differ (compare the session file and the samples file contents), the build
  stops and names the session.
- `training-data check [dataset...]` rebuilds the fingerprint and normalization
  settings from the datasets without writing, compares them with the committed
  `gestures.json`, prints what differs and exits with a non-zero status when
  they do not match.
- `training-data summary` prints the counts per label and per author from the
  committed table.

**Acceptance criteria.**

- [x] A synthetic dataset gives a table with every column of `TD` 5.2, and the
      normalized values equal the library normalizer's output.
- [x] Rejected samples are left out; labels are copied as they are.
- [x] Building twice gives identical content (compare the data frames, not the
      file bytes), and the order of the dataset arguments does not matter.
- [x] The fingerprint changes when a label or a status changes, and not when
      only `builtAt` changes.
- [x] A session present in two datasets is used once; differing copies stop the
      build with a message naming the session.
- [x] `check` exits 0 on matching data and non-zero, with a message, on a
      changed dataset.
- [x] A `gestures.json` with an unknown `formatVersion` is refused by `check`
      and `summary`, and by the loader of TR-A2.
- [x] `gestures.json` records `sourceCommit` as the short git commit when the
      repository has one, and an empty string otherwise.
- [x] Building the shared datasets (about 4,800 samples) takes seconds.
- [x] A helper that writes a small synthetic dataset folder with distinct
      shapes (for example a circle, a line and a zigzag, with noise, several
      authors and sessions) exists for the tests of this and later tasks.

**Implementation notes.** `wand_train/data/builder.py` and `format.py`. Read
data with the library's dataset store (DC-L12 and the existing load
functions). Use `pyarrow` list columns for the raw positions and the steps;
`pandas` for the in-memory table. Put the synthetic dataset helper where the
tests of several tasks can import it (for example `training/tests/synthetic`
or `wand_core/testing`).

### TR-A2 Gesture sets

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A1
- **Requirements**: R2, N1, N5
- **Design**: TD 3, 5.3

**Description.** Load the training data and provide a gesture set, a view of
rows of the table, with these operations (`TD` 5.3):

- `load(folder)` reads `training-data/` and returns a gesture set covering all
  rows; it refuses an unknown format version.
- `select(...)` keeps the rows whose column has a given value or one of a list
  of values (for example `author` or `label`), and returns a new set.
- `shuffle(seed)` returns a new set with the rows in a random order that
  depends only on the seed.
- `split(fractions, seed, stratify=True)` returns one set for each fraction
  (for example `[0.8, 0.2]`); with `stratify` every set keeps the label shares
  as closely as the sizes allow. The same table, seed and fractions give the
  same sets. Every row is in exactly one set.
- `concat(sets)` returns the set holding the rows of the given sets (used to
  join the training folds).
- `batches(size)` yields batches of the normalized gestures and labels. The
  set also returns all its normalized gestures (rows of 190 numbers) and
  labels at once, and gives access to the raw positions of a row, for the
  evaluator.
- `counts()` returns the number of rows per label and per author; `len` works.
- A **train and test split** helper: `train_test_split(fraction=0.2, seed)`
  returns the training set and the test set of `TD` 5.3 (a stratified split
  of all rows).

Sets are views: they keep row positions into the loaded table and copy no
data.

**Acceptance criteria.**

- [x] Each operation gives the expected rows and shapes on a small table.
- [x] `shuffle` and `split` are deterministic for a seed and differ for another
      seed; the union of the parts of `split` equals the input, with no row
      twice.
- [x] With `stratify`, the label shares of every part are within one row of
      the proportional share.
- [x] `select` then `split` keeps only the selected rows.
- [x] `batches(size)` covers every row once, and the last batch may be smaller.
- [x] Creating views does not copy the table (check that the underlying arrays
      are shared).
- [x] The default train and test split is 80 and 20 percent.

**Implementation notes.** `wand_train/data/gestureset.py`. Hold the table once
and a NumPy array of row indices in each set. For the stratified split, shuffle
within each label with a seeded generator and cut each label's rows by the
fractions.

### TR-A3 Trainer base and metrics

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A2, TR-L2
- **Requirements**: R3, N3, N5
- **Design**: TD 3, 6

**Description.** The trainer base, the standard metrics and a fake family for
tests.

A **trainer** trains a model of one family on a gesture set it is given and
evaluates it on another set it is given. It knows nothing about folds. Its
interface:

- `family`: the family name.
- A declaration of the hyperparameters it accepts: for each its name, its kind
  (integer, float, string choice or boolean), its default and, where it
  applies, its range or choices. `validate(hyperparameters)` fills in
  defaults, and rejects an unknown name, a value of the wrong kind and a value
  out of range, with an error that names the hyperparameter.
- `train(training_set, evaluation_set, hyperparameters, seed)` validates the
  hyperparameters, trains the model on the training set and returns a result
  holding the metrics on the evaluation set and, on request, the predictions
  (a Prediction for every gesture of the evaluation set). Anything learned from
  data (for example feature scaling) uses the training set only.
- `save(folder, extra_fields=None)` writes the trained model in the form the
  library's classifier loads (TR-L2): the model file and `classifier.json`
  with `formatVersion`, `family`, `labels` (the label ids in probability
  order), `normalization` (`points` and `version` from the library), and any
  extra fields given.

The **base class** does the common work: it validates, calls the subclass to
fit and to give probabilities, computes the standard metrics and the
predictions, and writes `classifier.json`. Subclasses only fit the model,
give probabilities for gestures and write their model file. A subclass may
report further metrics. The standard metrics (`TD` 6): `accuracy`,
`macro_f1`, `log_loss`, `time_per_gesture_ms` (the mean time to predict one
gesture, measured one gesture at a time over up to 200 evaluation gestures)
and `train_seconds`. The confidence of a prediction is the probability of the
predicted label.

A **registry** maps a family name to its trainer. A **fake family**, used by
tests, trains by computing the mean normalized gesture of each label and
predicting from the distances (convert distances to probabilities with a
softmax), accepts one float hyperparameter (for example `sharpness`) and
registers a loader in the library's registry (TR-L2).

**Acceptance criteria.**

- [x] The standard metrics are computed correctly on hand-made predictions
      (accuracy, macro F1 and log loss against hand-computed values).
- [x] An unknown hyperparameter, a wrong kind and an out-of-range value each
      raise an error naming the hyperparameter; missing ones take their
      defaults.
- [x] The fake family beats chance on a synthetic set of distinct shapes.
- [x] A trainer uses exactly the two sets it is given: a test shows that data
      outside them never reaches the model.
- [x] Scaling or any other learned value comes from the training set only (a
      test with a fake that records the data it saw).
- [x] The result can include the predictions, with label, confidence and
      probabilities for every evaluation gesture.
- [x] A model saved by the fake family loads with the library's `load`, and its
      predictions equal those made at training time.
- [x] A subclass can add its own metrics, and they are returned beside the
      standard ones.
- [x] A family can be added by writing a subclass and registering it, with no
      change to the base or to other families.

**Implementation notes.** `wand_train/trainers/base.py`, `metrics.py`,
`registry.py`, `fake.py`. Use `scikit-learn`'s metric functions or your own;
handle labels absent from the evaluation set in the macro average (skip
them) and clip probabilities in the log loss.

### TR-A4 Experiment definitions

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-F1
- **Requirements**: R4, N5
- **Design**: TD 7

**Description.** Load, validate and enumerate experiment definitions
(`TD` 7).

- `load(path)` reads a JSON definition with camel case keys (converted to snake
  case in Python) with `formatVersion`, `name`, `family`, `validation`,
  `comparator` and `hyperparameters`.
- Validation errors name the key: an unknown key at any level, a missing
  required key, `name` different from the file name without `.json`, a
  `validation.scheme` other than `kFold` or `singleSplit`, `folds` below 2,
  `fraction` outside 0 to 1 (exclusive), and an invalid hyperparameter entry.
  `validation.folds` defaults to 5 and `validation.fraction` to 0.2.
- A hyperparameter entry is a **range** `{min, max, count, type}` with
  `type` `linear` or `log` and an optional `integer` flag, or a **list** of
  values. A range is invalid when `min` is above `max`, `count` is below 1, or
  the type is `log` and `min` is zero or less. A list must not be empty.
- `enumerate_candidates(definition)` returns the hyperparameter candidates in
  a fixed order: the hyperparameters in the order they appear in the file, all
  combinations, with the last hyperparameter changing fastest. A range gives
  `count` values from `min` to `max` inclusive, spaced evenly (`linear`) or
  evenly in logarithm (`log`); `count` 1 gives `[min]`. With `integer`, values
  are rounded to whole numbers and duplicates are removed, keeping the first.
  A list gives its values as they are. The number of candidates is the product
  of the numbers of values.
- The `comparator` entry is kept as a name and a dictionary of settings; the
  explorer (TR-A5) interprets it.

**Acceptance criteria.**

- [x] The example definitions of `TD` 7 load, and the 3 x 3 x 5 example
      enumerates 45 candidates.
- [x] Linear, log, integer-with-duplicates, single-count and list entries give
      the expected values (compare with hand-computed lists).
- [x] The enumeration order is the one stated, and repeating it gives the same
      list.
- [x] Each kind of invalid definition is rejected with a message that names the
      key (one test each).
- [x] The camel case to snake case conversion uses the library's casing
      helpers.

**Implementation notes.** `wand_train/definitions.py` and
`explore/enumerate.py`. Use `pydantic` models (already a dependency of the
library) or hand-written checks. Use `itertools.product`. Write definitions to
and read them from `experiments/<family>/<name>.json`; a family's
example definition is added by its own task.

### TR-A5 Explorer

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3, TR-A4
- **Requirements**: R5.1 to R5.4, R5.8, N1, N2, N3, N5
- **Design**: TD 3, 8

**Description.** The explorer, the comparator and the validation schemes.

- A **comparator** decides which of two candidate results (section 2.4) is
  better. The interface compares two results and says which ranks first, or
  that they tie. `ByMetric` is the first implementation: its settings are
  `metric` (a metric name) and `direction` (`max` or `min`), and it compares
  the mean of that metric. A **comparator registry** maps the name used in the
  definition (`byMetric`) to the comparator and builds it from the settings;
  an unknown name or invalid settings are errors.
- The **explorer** base class is given a trainer, the experiment definition
  and a comparator. `explore(training_set, seed, progress=None,
  on_candidate=None)`:
  1. Enumerates the candidates (TR-A4) and checks every one with the trainer's
     validation, before any training, so a bad value fails at once;
  2. Asks its subclass for the folds of the training set, once, so that every
     candidate is validated on the same folds (the folds are pairs of a
     training part, which is the union of the other parts, and a validation
     part);
  3. For each candidate and each fold, calls the trainer with the training
     part and the validation part, and collects the metrics;
  4. After each candidate's folds, builds its candidate result (the mean and
     the standard deviation of each metric over the folds) and calls
     `on_candidate` with the candidate number, the per-fold metrics and the
     result, so the caller can store it;
  5. When all are done, sorts the candidate results with the comparator (stable:
     equal candidates keep their enumeration order) and returns them.
  `progress` is called after each fold with the counts done and total.
- The explorer never sees the test set: it is given only the training set.
- Subclasses: `KFoldExplorer` shuffles the training set with the seed and splits
  it into `folds` stratified parts of equal share, using each part once for
  validation; `SingleSplitExplorer` makes one stratified split with
  `1 - fraction` for training and `fraction` for validation.
- An **explorer factory** builds the explorer for a definition: the trainer
  from the trainer registry (TR-A3), the comparator from the comparator
  registry, and the subclass for the validation scheme.

**Acceptance criteria.**

- [x] With a fake trainer that returns known metrics for each candidate and
      fold, the results, aggregates (mean and standard deviation) and ranking
      match hand-computed values, for `max` and for `min`.
- [x] With k-fold, every training row is a validation row in exactly one fold,
      and training and validation parts never overlap.
- [x] Every candidate is evaluated on the same folds (the fake trainer records
      the folds it was given).
- [x] A test set passed in by mistake is impossible: `explore` takes only the
      training set, and a test confirms rows of a held-out set never reach a
      trainer.
- [x] A candidate with an invalid hyperparameter fails before any training, and
      the error names the hyperparameter and the candidate.
- [x] Equal candidates keep their enumeration order.
- [x] `on_candidate` is called once per candidate, in order, as each finishes,
      and `progress` counts every fold.
- [x] An unknown comparator name or invalid comparator settings are rejected.
- [x] A new validation scheme or comparator can be added without changes to the
      explorer base.

**Implementation notes.** `wand_train/explore/explorer.py` and
`comparator.py`. Use `functools.cmp_to_key` with the comparator. Seed the
fold shuffling with the run's seed. Pass the seed to the trainer as well.

### TR-A6 Stored explorations

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A5
- **Requirements**: R5.5 to R5.7, R5.8, N1
- **Design**: TD 8, 11

**Description.** Store explorations on disk, reload them and answer questions
about them, and provide the `explore` and `show` commands.

- `wand-train explore <definition> [--seed 42] [--test-fraction 0.2]
  [--training-data <folder>] [--reports <folder>]` loads the training data,
  makes the training and test split (`train_test_split` of TR-A2, with the
  seed and the fraction), checks the definition (TR-A4), prints the number of
  candidates, runs the explorer on the training set only, and stores the run
  in `<reports>/<family>/exploration/<run id>/` (default reports folder:
  `reports/`). It prints progress and the best candidates at the end.
- The run folder (`TD` 8) holds `definition.json` (a copy of the definition as
  it was run), `run.json` (the seed, the test fraction, the training data
  fingerprint, the definition's name, the start and end times, the number of
  candidates and the tool version), and `results.csv` with one row for each
  candidate and fold: the columns `candidate` and `fold`, then one column for
  each hyperparameter and one for each metric (snake case in the file header).
  Rows are appended and flushed as each candidate finishes, so an interrupted
  run keeps what was measured. A run folder is never overwritten: a folder that
  exists is an error.
- **Reloading.** `ExplorerFactory.from_run(folder)` rebuilds the explorer from
  `definition.json` and `run.json`, and loads `results.csv`, with no training.
  The ranking is computed from the results each time. It supports:
  `best()`, `top(n)`, `metrics(candidate)` (per fold and aggregated) and
  `effect(hyperparameter, metric)` (the mean of the metric at each value of the
  hyperparameter). For an interrupted run, only candidates with all their folds
  are ranked, and the answer says the run is incomplete.
- `wand-train show <run id or folder> [--top 5] [--effect <hyperparameter>
  --metric <name>]` prints these answers. The run id is looked up under the
  reports folder.

**Acceptance criteria.**

- [x] A run on a synthetic training set with the fake family leaves
      `definition.json`, `run.json` and `results.csv` with the stated columns
      and one row per candidate and fold.
- [x] `run.json` records the seed, the test fraction and the training data
      fingerprint.
- [x] Killing a run half way leaves a `results.csv` with the finished
      candidates; `show` works on it and says it is incomplete.
- [x] Reloading a finished run gives the same ranking, best candidate, metrics
      and effects as the run printed.
- [x] A changed comparator setting in a copy of `definition.json` re-ranks the
      stored results without error.
- [x] A second run never overwrites the first: a run id whose folder already
      exists stops the command with a clear message.
- [x] `explore` never loads or touches the test set rows beyond making the
      split.
- [x] A definition that does not validate stops the command before any training
      and prints the reason; the exit status is non-zero.
- [x] `show --effect` prints the mean of the metric for each value of the
      hyperparameter.

**Implementation notes.** `wand_train/explore/runs.py`. Use the `csv` module or
`pandas` for `results.csv`. Format the run id time in local time as
`yyyymmdd-HHMMSS`. The report that `explore` writes at the end is added by
TR-A9.

### TR-A7 Evaluator

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3
- **Requirements**: R6.3 to R6.6, N5
- **Design**: TD 9.2, 9.3

**Description.** The evaluator builds the test cases from the test set, runs a
trained model over them and computes every measure of `TD` 9.2 and 9.3.

- **Test cases.** For each row of the test set: a **spell** case (its
  normalized gesture and label), and a **backward** case: the same raw
  positions in reverse order, with times measured from the new first position
  (`t' = last_time - t`, listed from the last position to the first), and the
  `horizontal` and `vertical` lists reversed. The backward gesture is
  normalized with the library's normalizer, using the row's frame size. The
  correct outcome of a spell case is its label; of a backward case, "not
  recognized".
- **Input.** A function that returns the probability of every label for a batch
  of normalized gestures (the trained model's), the label order, and the test
  set. The evaluator is given no data beyond the test set.
- **Output.** A table of predictions, one row for each test case: `sampleId`,
  `kind` (`spell` or `backward`), `correctLabel` (null for backward),
  `predictedLabel`, `confidence`, the `probabilities` (a list in label order)
  and `timeMs` (the time to predict that one gesture, measured one gesture at a
  time). And the measures:
  - On the spell cases, without a threshold: `accuracy`, `macro_f1`,
    `log_loss`; the **label AUC** of each label against the others (computed
    from that label's probability, skipping a label with no positives or no
    negatives and listing it as skipped) and their mean; the confusion matrix;
    the precision and recall of each label;
  - The **rejection AUC**: the area under the ROC curve for telling spell cases
    (positive) from backward cases (negative), with the confidence as the
    score;
  - The mean and 95th percentile of `timeMs`;
  - The **curve data**, for every threshold from 0 to 1 in steps of 0.01 (101
    values): the recognition rate (spell cases recognized with the right
    label), misrecognition rate (recognized with a wrong label), missed rate
    (not recognized) and backward false trigger rate (backward cases
    recognized), where a case is recognized when its confidence is at or above
    the threshold;
  - The **threshold information**: the lowest threshold in the curve at which
    the backward false trigger rate is at or below a limit (default 0.05), or
    none if no threshold meets it.

**Acceptance criteria.**

- [x] Reversing a gesture reverses the positions and re-times them as stated; a
      test with known positions checks the result.
- [x] Every measure matches a hand-computed value on small hand-made
      predictions (a perfect classifier, a random one, a mix), including the
      label AUC, the rejection AUC (1.0 for perfect separation, 0.5 for equal
      scores), the confusion matrix and the curve data.
- [x] At threshold 0 the recognition rate equals the accuracy, and every
      backward case is recognized; at threshold 1 only cases with confidence 1
      are recognized.
- [x] The threshold information is the lowest qualifying threshold, and is
      reported as none when the limit cannot be met.
- [x] A label with no spell cases or with all of them is skipped for its AUC
      without failing.
- [x] The predictions table has the stated columns, and every measure can be
      recomputed from it alone (a test recomputes accuracy, the curve data and
      the rejection AUC from the table).
- [x] The evaluator uses only the test set it is given.

**Implementation notes.** `wand_train/evaluate.py`. `scikit-learn`'s
`roc_auc_score` is fine for the AUC values. The time per gesture is measured by
calling the prediction function for one gesture at a time.

### TR-A8 Final training and models

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A6, TR-A7, TR-L2
- **Requirements**: R6.1, R6.2, R6.6 to R6.8, R7.4, R7.6, R7.7, N1, N2
- **Design**: TD 9, 10

**Description.** Train the chosen hyperparameter candidate on the whole
training set, evaluate it once on the test set, and save the model and the
results.

`wand-train train <run id> [--candidate <n>]` or `wand-train train --family
<family> --values <file>`, with `[--seed] [--test-fraction]
[--training-data <folder>] [--reports <folder>] [--models <folder>]
[--max-false-trigger 0.05]`:

1. Reads the hyperparameter candidate: the stated candidate of the exploration
   run (default: the best, by the stored ranking), whose run folder provides
   the seed, the test fraction and the training data fingerprint; or the values
   in a JSON file. It stops with a clear message if the training data's
   fingerprint differs from the one the exploration recorded.
2. Makes the same training and test split as the exploration (TR-A2, with the
   same seed and fraction).
3. Trains the model with the trainer on the whole training set, evaluating on
   the test set (TR-A3), and runs the evaluator (TR-A7) with the trained
   model's prediction function.
4. Allocates a model id `<family>-<yyyymmdd-HHMMSS>`; neither folder below may
   exist already.
5. Writes `<reports>/<family>/training/<model id>/` with `source.json` (the
   exploration run id and candidate number, or null; the hyperparameter values
   used; the seed; the test fraction; the training data fingerprint),
   `metrics.csv` (the measures without a threshold, and the curve data, one
   row per threshold), and `predictions.parquet` (the table of TR-A7).
6. Saves the trained model to `<models>/<family>/<model id>/` with the trainer's
   `save`, and adds to `classifier.json` the fields `modelId`,
   `hyperparameters`, `metrics` (a summary: accuracy, macro F1, log loss, label
   AUC mean, rejection AUC), `trainingDataFingerprint` and `reportPath`. The
   classifier carries no threshold.
7. Loads the saved classifier with the library's `load` and checks that its
   predictions for the test set equal those of the evaluation; stops with an
   error if not.

The test set is never used to train: the saved model is the one that was
evaluated.

**Acceptance criteria.**

- [x] On a synthetic dataset with the fake family, `train <run id>` writes every
      file named above and the model folder, and prints their paths.
- [x] The split used by `train` equals the split of the exploration it follows
      (same sample ids in the test set).
- [x] The trainer is given the training set to train on and the test set to
      evaluate on, and no row is in both (a test checks).
- [x] `classifier.json` has the stated fields and no threshold; the model loads
      with the library alone, without importing `wand_train` (check in a
      subprocess or with an import guard).
- [x] A changed training data fingerprint stops the command before any
      training.
- [x] Two models never share an id or overwrite files; deleting the exploration
      run folder leaves the training report and the model intact.
- [x] `--values` with a file of hyperparameter values works without an
      exploration run, and `source.json` then records the values and a null
      exploration run.
- [x] An unknown candidate number, an unknown run id and a family without a
      registered trainer give clear errors.

**Implementation notes.** `wand_train/models.py` and the `train` command in
`cli.py`. The seed of a run without an exploration is `--seed` (default 42).
Writing the report that goes with the training run is added by TR-A9.

### TR-A9 Reporter

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A6, TR-A8
- **Requirements**: R7.1 to R7.5, N5
- **Design**: TD 10.3, 11

**Description.** Write Markdown reports with figures, and the index, for
explorations and training runs.

- The **exploration report** (`report.md` and `figures/` in the run folder): the
  definition's key settings (family, validation scheme, comparator), the
  training data fingerprint, the seed, a table of the hyperparameter
  candidates in rank order with their hyperparameter values, the compared
  metric's mean and standard deviation and the other metrics' means, and for
  each hyperparameter that has more than one value a chart of the compared
  metric (mean, with the spread as error bars) against its values.
- The **training report** (`report.md` and `figures/` in the training folder):
  the split sizes, the hyperparameters, the model id and its source, the
  threshold-free measures as a table, the label AUC per label, the confusion
  matrix (as a table), the precision and recall per label, the timing, a chart
  of the recognition, misrecognition and missed rates and the backward false
  trigger rate against the threshold, the ROC curve of the rejection AUC, and
  the threshold information with a sentence that training chooses no
  threshold.
- Figures are PNG files referenced by relative links, drawn with `matplotlib`
  with the `Agg` backend so no display is needed.
- The **index** (`reports/index.md`): for each family, the explorations (run id,
  date, the best candidate's compared metric) and the models (model id, date,
  accuracy, rejection AUC), each with a relative link to its report. It is
  rebuilt from the folders each time any report is written and by
  `wand-train index`. A deleted exploration folder disappears from the index.
- `explore` and `train` call the reporter when they finish.

**Acceptance criteria.**

- [ ] After an exploration and a training run on synthetic data, the reports,
      figures and index exist; every relative link in them points to an
      existing file.
- [ ] The exploration report lists candidates in rank order with the stated
      columns; the training report shows every item listed.
- [ ] The index lists every exploration and model by family, and updates after
      a new run and after a run folder is deleted.
- [ ] Reports are generated without a display (headless).
- [ ] Reports use only the stored files (`results.csv`, `metrics.csv`,
      `predictions.parquet`, `source.json`, `definition.json`, `run.json`), so
      they can be regenerated later without training.

**Implementation notes.** `wand_train/reports/`. Build Markdown tables with
plain string formatting. Keep every line of generated text reasonable;
generated reports are not subject to the 80 column rule.

## 9. Verification tasks

### TR-V1 End-to-end test

- **Type**: test
- **Status**: Completed
- **Depends on**: TR-A9
- **Requirements**: N1, N2, N5, N6
- **Design**: TD 12

**Description.** One automated test that runs the whole flow on a small
synthetic dataset with the fake family, without a camera: build the training
data, explore, train, report, and load the model.

**Acceptance criteria.**

- [ ] Building, exploring (k-fold and single split, in two runs), training and
      reporting run in sequence through the command line functions, and leave
      every file of `TD` 10.
- [ ] A second exploration with the same seed gives the same folds, results
      and ranking.
- [ ] The test set's sample ids never appear in any fold of the exploration or
      in the training set.
- [ ] The saved model loads with `wand_core` alone and predicts the same labels
      and confidences as in the run.
- [ ] Deleting the exploration folder leaves the model, the training report
      and `wand-train index` working.
- [ ] The test needs no camera, no real dataset and runs in seconds.

**Implementation notes.** Put it in `training/tests/test_end_to_end.py`, using
the synthetic dataset helper of TR-A1.

### TR-V2 Real datasets

- **Type**: test
- **Status**: Completed
- **Depends on**: TR-V1, DC-F3, TR-M3, TR-K3, TR-G3, TR-R3, and the tasks
  of any other family
- **Requirements**: N4
- **Design**: TD 5.2, 8, 9; Fam 5; Svm 5; Lr 5; Rf 5

**Description.** Run the tool by hand on the real datasets in `data/` with each
family that has been implemented, and check the results. This task can start
only when at least one family is designed and implemented (section 1). Record
what was found in `docs/notes.md` or in the task.

**Acceptance criteria.**

- [x] `training-data build` on the real datasets takes seconds and its
      `check` passes; the counts in `summary` match the datasets.
- [x] An exploration and a training run complete for each implemented family;
      reports and models are in `reports/` and `models/`.
- [x] The exploration times are reasonable on a laptop (N4); slow ones are
      noted. For the MLP, `mlp-coarse` is run on the real training data, then
      `mlp-fine` around its best candidate, and the best candidate of the
      fine run is trained; the times and the chosen hyperparameters are
      recorded.
- [x] For the SVM, `svm-coarse` is run on the real training data, then
      `svm-fine` edited around its best candidate, and the best candidate of
      the fine run is trained; the times, the chosen hyperparameters and the
      test results are recorded.
- [x] A saved MLP loads and predicts in an environment where PyTorch is not
      installed (N6).
- [x] A saved SVM loads and predicts in an environment where scikit-learn is
      not installed (N6).
- [x] For logistic regression, `logreg-coarse` is run on the real training
      data, then `logreg-fine` around its best candidate, and the best
      candidate of the fine run is trained; the times, the chosen
      hyperparameters and the test results are recorded, and the saved model
      loads where scikit-learn is not installed (N6).
- [x] The same for the random forest, with `forest-coarse` and
      `forest-fine`.
- [x] A person reads one exploration report and one training report and
      confirms they are understandable. (The team read the reports of all
      four families to write the final report, `submissions/final-report/`.)
- [x] The committed `training-data/` matches the committed datasets (`check`
      passes) before a pull request merges.

**Progress (2026-12-06).** Done:

- The build of the real datasets took 2.2 seconds: 7,040 gestures from 39
  sessions, fingerprint `1cd509b48ea3`. `check` passes and the `summary`
  counts (7,040, 954 to 1,020 per label) agree with the build.
- `mlp-coarse` was explored on the real training data: run
  `20261205-224452-mlp-coarse`, 27 candidates by 5 folds, 5 min 29 s start to
  finish, 328 s of training. Best by log loss: candidate 13 (2 layers of 128
  units, learning rate 0.0001), 0.0109. 17 of 27 candidates are within one
  standard deviation of it, so their order is not reliable. Learning rate 0.01
  is clearly the weakest. 6 of 135 fits ran to the 200-epoch limit, all at
  learning rate 0.0001.
- An earlier run on incomplete data was discarded. Its training time was
  166 s for the same definition, so timings between runs reflect machine load
  as well as the code.

Still to do: `mlp-fine` (raise `maxEpochs` first, because of the capped fits),
the training run of the best candidate, loading the saved MLP where PyTorch is
not installed, and a person's reading of an exploration report and a training
report.

**Progress (2026-12-12), SVM.** The training data was rebuilt before these
runs (7,101 gestures, fingerprint `6bfd0c2d772c`), so the `mlp-coarse` run
above no longer matches it and must be repeated before an MLP is trained from
it. Done for the SVM:

- `svm-coarse`: run `20261212-194628-svm-coarse`, 32 candidates by 5 folds,
  3 min 50 s start to finish, 225 s of training. Best by log loss: `poly`,
  `c` 10, `gamma` 0.01, 0.0105 +/- 0.0019; `c` 100 gives the same model and
  `c` 1 is within the spread. The best `rbf` candidate (`c` 100, `gamma`
  0.001) scores 0.0132. `gamma` 0.1 is clearly the weakest for `rbf`. No fit
  reached the iteration limit.
- `svm-fine` was centred on that candidate (`poly`, `c` 10, `gamma` 0.003 to
  0.03, `degree` 2 to 4, `calibrationC` 0.1 to 10): run
  `20261212-195047-svm-fine`, 27 candidates by 5 folds, 44 s. Best:
  candidate 24, `poly`, `c` 10, `gamma` 0.03, `degree` 3, `calibrationC` 10,
  0.0085 +/- 0.0028. The next four candidates are within one standard
  deviation, and `gamma` and `calibrationC` sit at the top of their ranges;
  `gamma` 0.1 scored worse in the coarse run.
- `wand-train train` of that candidate: model `svm-20261212-195143`, 3.3 s.
  On the 1,421 test gestures: accuracy 0.9979, macro precision, recall and F1
  0.9979, log loss 0.0090, mean label AUC 1.0000, 3 errors. The rejection AUC
  is 0.7046 and no threshold keeps the backward false trigger rate at or
  below 0.05: at a threshold of 0.95 it is still 0.75. Many backward spells
  are classified as one other spell with high confidence (backward `revelio`
  as `silencio` 152 of 202 times, backward `silencio` as `revelio` 173 of
  203), which suggests that some spells are close to the reverse of others.
  Classification takes 0.054 ms per gesture.
- The saved SVM (`model.npz`, 0.96 MB) loads and predicts in an environment
  with only `wand-core` installed: no scikit-learn, PyTorch or `wand-train`.

Still to do for the SVM: a person's reading of its reports.

**Progress (2026-12-12), MLP, logistic regression and random forest.** All
runs use the training data of fingerprint `6bfd0c2d772c` and seed 42. The
results files `results/mlp.md`, `results/logreg.md` and `results/forest.md`
give the full test results; in short:

- MLP: `mlp-coarse` was repeated on the current data (run
  `20261212-203939-mlp-coarse`, 27 candidates by 5 folds, 2 min 52 s; one fit
  reached the 200-epoch limit). Best: 2 layers of 128 units, learning rate
  0.0001, 0.0135 +/- 0.0050. `mlp-fine` was centred on it, with `maxEpochs`
  raised to 400 (run `20261212-204256-mlp-fine`, 12 candidates, 1 min 29 s,
  no capped fit). Best: dropout 0.1, weight decay 0.001 (the top of its
  range), 0.0130 +/- 0.0044. Model `mlp-20261212-204456`, 6.5 s: accuracy
  0.9979, macro F1 0.9979, rejection AUC 0.9680; at a threshold of 0.99 the
  backward false trigger rate is still 0.18.
- Logistic regression: `logreg-coarse` (run
  `20261212-204926-logreg-coarse`, 8 candidates, 3 s) chose `c` 1;
  `logreg-fine` was narrowed to `c` 0.3 to 3 (run
  `20261212-204937-logreg-fine`, 7 candidates, 3 s) and chose `c` 0.646,
  0.0188 +/- 0.0067, with every candidate within one standard deviation. No
  fit reached the iteration limit. Model `logreg-20261212-204944`, 2.6 s:
  accuracy 0.9972, rejection AUC 0.7583.
- Random forest: `forest-coarse` (run `20261212-204947-forest-coarse`, 36
  candidates, 2 min 40 s) chose 300 trees, leaves of 1, a share of inputs of
  0.3 (the top of its range) and `entropy`, 0.0489 +/- 0.0053.
  `forest-fine` was centred on it (300 to 1,000 trees, shares 0.15 to 0.6;
  run `20261212-205241-forest-fine`, 9 candidates, 6 min 55 s) and chose
  1,000 trees and a share of 0.15, 0.0474 +/- 0.0043; 300 trees score 0.0476.
  Model `forest-20261212-205957`, 12.5 s, 12.2 MB: accuracy 0.9979,
  rejection AUC 0.9945, and the backward false trigger rate is at or below
  0.05 from a threshold of 0.60, the only family that reaches it.
- The saved MLP, logistic regression and random forest (and the SVM) load
  and predict in an environment with only `wand-core` installed: no
  PyTorch, scikit-learn or `wand-train`.

Still to do: a person's reading of an exploration report and a training
report.

## 10. MLP family tasks

The MLP is the first real family. Its design is `Fam`
(`training/docs/family-mlp.md`); the group letter is `M`. The classifier in the
library comes first, because the trainer saves what it loads and predicts with
it.

### TR-M1 MLP classifier

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-L2
- **Requirements**: R3.5, N6
- **Design**: Fam 7; Lib 13

**Description.** The library side of the `mlp` family in `wand-core`: load a
saved MLP and predict with numpy only.

A saved MLP is a folder with `classifier.json` (family `mlp`) and `model.npz`
(`Fam` 7). `model.npz` holds these arrays and nothing else:

- `means` and `deviations`: one value each per input, 190 numbers (the
  normalized gesture's size for the classifier's `points`). Deviations are
  never zero (the trainer stores 1 for a constant input).
- `weights0`, `biases0`, `weights1`, `biases1`, and so on, without gaps: the
  linear layers in order. `weightsN` has one row per input of the layer and
  one column per output; `biasesN` has one value per output. The first layer
  has 190 inputs, each layer's inputs are the previous layer's outputs, and
  the last layer has one output per label in `classifier.json`.
- `activation`: a string, `relu` or `tanh`, the activation after every layer
  but the last.

The classifier computes `(gesture - means) / deviations`, then for each layer
but the last `activation(inputs @ weights + biases)`, then the last layer
without an activation, then a softmax. The softmax subtracts the row maximum
first so that large values do not overflow. It returns probabilities as
`Classifier.predict_probabilities` requires (`TR-L2`).

- The loader reads `model.npz` with pickling disabled, and rejects with a clear
  `ClassifierError` (a subclass or the existing `InvalidClassifierFileError`)
  that names the problem: a missing file, a missing array, a layer whose shape
  does not follow from the previous one, a first layer that does not take 190
  inputs, a last layer whose outputs differ from the number of labels, a
  `means` or `deviations` array of the wrong length, and an unknown
  activation.
- The family registers its loader so that `load(folder)` finds it without the
  caller registering anything.
- The classifier can also be built directly from the arrays, the labels and
  the number of points, without a folder. The trainer (TR-M2) uses this.
- Nothing in this family imports PyTorch, scikit-learn or `wand_train`.

**Acceptance criteria.**

- [x] For a small model whose weights are set by hand (two hidden layers,
      three labels), the probabilities equal values computed by hand, for
      `relu` and for `tanh`.
- [x] The probabilities sum to 1 (to 1e-6), also for inputs that make the last
      layer's outputs very large (no overflow), and the label and confidence
      follow `TR-L2`.
- [x] Batch and single predictions agree.
- [x] `load` of a saved folder finds the family with no explicit registration.
- [x] Each invalid `model.npz` in the list above is rejected with a message
      that names the problem (one test each).
- [x] A file that holds a pickled object array is rejected, and no pickle is
      ever loaded.
- [x] With `torch` made unimportable in the test (for example by setting
      `sys.modules["torch"]` to `None`), a model loads and predicts.
- [x] A classifier built from arrays in memory predicts the same as one loaded
      from a folder holding the same arrays.

**Implementation notes.** `wand_core/classifiers/mlp.py`. Register in the
registry at import of `wand_core.classifiers` (a lazy loader function is fine),
without importing anything but numpy. Tests in
`lib/tests/test_classifiers_mlp.py`; write the folder in the test with numpy
and `json`, not with the trainer, which does not exist yet.

### TR-M2 MLP trainer

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3, TR-M1
- **Requirements**: R3.1, R3.4, R3.6, R3.7, N1, N2, N3, N5
- **Design**: Fam 3, 4, 7; TD 6

**Description.** The trainer of the `mlp` family, a subclass of the trainer
base (`TR-A3`), and the registration of real families with the command line.

*Hyperparameters.* The trainer declares these (snake case in Python, camel
case in definitions and files; `Fam` 3.3). `validate` fills in the defaults and
rejects an unknown name, a wrong kind and an out-of-range value, naming the
hyperparameter, as `TR-A3` requires.

| Name | Kind | Default | Minimum | Maximum or choices |
|---|---|---|---|---|
| `hidden_layers` | int | 2 | 1 | 6 |
| `hidden_units` | int | 128 | 4 | 1024 |
| `activation` | choice | `relu` | | `relu`, `tanh` |
| `dropout` | float | 0.1 | 0 | 0.8 |
| `learning_rate` | float | 0.001 | 0.00001 | 0.1 |
| `weight_decay` | float | 0.0001 | 0 | 0.1 |
| `batch_size` | int | 64 | 8 | 1024 |
| `max_epochs` | int | 200 | 1 | 2000 |
| `patience` | int | 15 | 1 | 200 |

*Training* (`Fam` 4), on the training set the trainer is given:

1. Compute the mean and standard deviation of every input from the training
   set. Replace a deviation of zero with 1. Scale the training set and the
   evaluation set with them.
2. Split off a stopping set of 10% of the training set, stratified by label
   and drawn with the seed. A label with two or more gestures puts at least
   one in the stopping set; a label with one gesture stays in the fitting set.
   The rest is the fitting set. The evaluation set is not used for any
   decision.
3. Build a network of `hidden_layers` layers of `hidden_units` units with the
   activation and dropout after each, and a last linear layer with one output
   per label (the trainer's label order). Initialize with a seeded He (`relu`)
   or Glorot (`tanh`) uniform scheme and zero biases. Optimize with Adam
   (`learning_rate`, `weight_decay`) on the cross-entropy loss, in shuffled
   batches of `batch_size`.
4. After each epoch compute the log loss on the stopping set. Keep a copy of
   the weights whenever it is the lowest so far. Stop when it has not improved
   for `patience` epochs or after `max_epochs`. Restore the best weights.
5. Convert the weights to numpy arrays (`Fam` 7) and build the library's MLP
   classifier from them (`TR-M1`). `predict_probabilities` of the trainer
   calls that classifier, so the metrics and the timing
   (`time_per_gesture_ms`) describe what inference computes.

*Saving.* `write_model` writes `model.npz` as `TR-M1` describes, with
`np.savez` and no pickled objects. `classifier.json` is written by the base
with `family` `mlp` and, from the model store, the hyperparameter values.

*Metrics.* Besides the standard metrics: `epochs_run`, `best_epoch` (counted
from 1), `stopping_log_loss` (at the best epoch) and `parameter_count` (all
weights and biases).

*Reproducibility.* Seed the random choices with the run's seed: the stopping
split, the initialization, the shuffles and the dropout. Train on the CPU with
deterministic algorithms enabled. The same training set, hyperparameters and
seed give identical weights on one machine.

*Registration.* A function that registers every real family's trainer is
called when `wand-train` starts, so that `explore` and `train` can use the
family named in a definition. This is the place where a later family adds
itself. The fake family stays registered by tests only. PyTorch is imported
when a network is built, not when `wand-train` starts.

**Acceptance criteria.**

- [x] The defaults, and each unknown name, wrong kind and out-of-range value
      above, behave as `TR-A3` requires (one test for each kind of error).
- [x] The means and deviations come from the training set given: with an
      evaluation set whose values differ greatly from the training set, the
      saved means equal those of the training set. A constant input is saved
      with deviation 1.
- [x] The stopping set is a stratified 10% of the training set, shares no
      gesture with the fitting set, and contains no gesture of the evaluation
      set.
- [x] On a synthetic training set whose stopping loss stops improving, training
      ends `patience` epochs after the best epoch, `best_epoch` and
      `epochs_run` are correct, and the weights are those of the best epoch
      (the saved model's stopping loss equals `stopping_log_loss`). With a
      small `max_epochs` training ends there.
- [x] On a synthetic set of distinct shapes, the trained network reaches high
      accuracy (a threshold stated in the test, far above chance).
- [x] Two runs with the same seed give identical saved arrays; different seeds
      give different ones.
- [x] `parameter_count` equals the hand-computed count for a small network.
- [x] The saved folder loads with the library's `load`, with `torch` made
      unimportable, and predicts the same probabilities as the trainer (to
      1e-5), the probabilities sum to 1, and `model.npz` loads with pickling
      disabled.
- [x] `wand-train` knows the family `mlp` without a test registering it; an
      unknown family is still an error.
- [x] The fake family's register and unregister helpers still work beside the
      real families.
- [x] `torch` and any other new dependency are declared in
      `training/pyproject.toml`, `uv.lock` is up to date, and the tests of the
      whole repository pass.
- [x] The tests use small networks and data and run in seconds.

**Implementation notes.** `wand_train/trainers/mlp.py`, and
`register_builtin_families` in a new `trainers/builtin.py` (not in
`registry.py`, which the trainer imports), called at the start of `main()` in
`cli.py`. Use `torch.manual_seed`, a `torch.Generator` for shuffling,
`torch.use_deterministic_algorithms(True)` and `torch.set_num_threads(1)` if
results differ between runs. A numpy `RandomState` or scikit-learn's
`train_test_split` with `stratify` can draw the stopping set. Prefer a
full-batch evaluation of the stopping loss each epoch. Copy the best weights
with `state_dict` and `copy.deepcopy`. Synthetic data: the helper of `TR-A1`.
Tests in `training/tests/test_mlp_trainer.py`.

### TR-M3 MLP experiment definitions

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-M2, TR-A5, TR-A6
- **Requirements**: R4, N4
- **Design**: Fam 6; TD 7

**Description.** The two experiment definitions of the family, and a test that
they work with the framework.

- `experiments/mlp/mlp-coarse.json`: exactly the definition in `Fam` 6
  (`kFold` with 5 folds, comparator `byMetric` on `log_loss` with direction
  `min`, `hiddenLayers` 1, 2, 3, `hiddenUnits` 64, 128, 256 and
  `learningRate` a log range from 0.0001 to 0.01 with a count of 3). It
  enumerates 27 candidates.
- `experiments/mlp/mlp-fine.json`: `kFold` with 5 folds, the same comparator,
  `hiddenLayers` [2], `hiddenUnits` [128], `activation` ["relu"],
  `learningRate` [0.001], `dropout` [0, 0.1, 0.3] and `weightDecay` a log
  range from 0.00001 to 0.001 with a count of 3. It enumerates 9 candidates.

**Acceptance criteria.**

- [x] Both files load with the definitions loader, their `name` equals the file
      name, and they enumerate 27 and 9 candidates.
- [x] Every candidate of both definitions passes the MLP trainer's validation.
- [x] A copy of `mlp-coarse` with its space cut to two candidates and
      `maxEpochs` set to a small value runs through `wand-train explore` on a
      synthetic training set and leaves the files of `TD` 8 with a ranking.
- [x] `wand-train train` on that run trains the best candidate and leaves the
      model and report of `TD` 10, and the model loads in the library.
- [x] The tests need no real dataset and run in seconds.

**Implementation notes.** The test lives in
`training/tests/test_mlp_experiments.py`. The reduced definition can be
written to a temporary folder by the test, from the committed file. Running
the real definitions on real data is `TR-V2`.

## 11. SVM family tasks

The support vector machine is the second real family. Its design is `Svm`
(`training/docs/family-svm.md`); the group letter is `K`, for kernel machines,
because `S` is the spike group (`docs/standards.md` section 1.1). The
classifier in the library comes first, because the trainer saves what it loads
and predicts with it.

Array names in `model.npz` are camel case, like the keys of the project's
other files (`docs/standards.md` section 4); Python variables are snake case.

### TR-K1 SVM classifier

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-L2
- **Requirements**: R3.5, N6
- **Design**: Svm 3.2, 3.3, 7; Lib 13

**Description.** The library side of the `svm` family in `wand-core`: load a
saved SVM and predict with numpy only.

A saved SVM is a folder with `classifier.json` (family `svm`) and `model.npz`
(`Svm` 7). With `L` labels (the labels of `classifier.json`, `L` at least 2),
`P = L * (L - 1) / 2` pairs, `S` support vectors and `N` inputs (190 for the
default 64 points; in general the normalized gesture's size for the
classifier's `points`), `model.npz` holds these arrays and nothing else:

| Array | Shape | Content |
|---|---|---|
| `means`, `deviations` | `N` | Scaling; deviations are never zero |
| `supportVectors` | `S` by `N` | Scaled support vectors, grouped by label |
| `supportCounts` | `L` | Integers: support vectors of each label |
| `dualCoefficients` | `L - 1` by `S` | One-versus-one coefficients |
| `intercepts` | `P` | One per pair |
| `kernel` | scalar string | `rbf`, `poly` or `linear` |
| `gamma` | scalar | Above zero |
| `coef0` | scalar | Any number |
| `degree` | scalar | An integer, at least 1 |
| `calibrationWeights` | `P` by `L` | Calibration linear map |
| `calibrationBiases` | `L` | Calibration offsets |

The classifier computes, for a batch of normalized gestures:

1. `scaled = (gestures - means) / deviations`.
2. The kernel matrix between `scaled` and `supportVectors`: `rbf` is
   `exp(-gamma * squared distance)`, `poly` is
   `(gamma * dot product + coef0) ** degree`, `linear` is the dot product.
   Compute the squared distance as `|u|^2 + |v|^2 - 2 u.v` and clip it at 0.
3. The decision values, one column per pair, pairs in the order
   (0, 1), (0, 2), ..., (0, L-1), (1, 2), ..., (L-2, L-1). The support vectors
   of label `i` are the rows from `sum(supportCounts[:i])` for
   `supportCounts[i]` rows. For the pair (i, j) with i < j, the decision value
   is the sum over the support vectors of label `i` of
   `dualCoefficients[j - 1, sv] * kernel(sv)`, plus the sum over the support
   vectors of label `j` of `dualCoefficients[i, sv] * kernel(sv)`, plus
   `intercepts[pair]`. This is the layout of scikit-learn's `dual_coef_` and
   `intercept_`, whose `decision_function` with the `ovo` shape it reproduces
   (for two labels as well); TR-K2 tests that.
4. `scores = decision_values @ calibrationWeights + calibrationBiases`, then a
   softmax that subtracts the row maximum first, so that large values do not
   overflow. It returns probabilities as `Classifier.predict_probabilities`
   requires (`TR-L2`).

The classifier also exposes the decision values of step 3 for a batch of
normalized gestures, so that the trainer's tests can compare them with the
solver's.

- The loader reads `model.npz` with pickling disabled, and rejects with a clear
  `InvalidClassifierFileError` that names the problem: a missing file, a
  missing array, an array of the wrong shape (each array of the table above),
  a non-numeric array where numbers are expected, `supportCounts` that are
  negative, not integers or do not sum to `S`, fewer than two labels, an
  unknown kernel, a `gamma` of zero or less, and a `degree` below 1 or not an
  integer.
- The family registers its loader when `wand_core.classifiers` is imported,
  so that `load(folder)` finds it without the caller registering anything.
- The classifier can also be built directly from the arrays, the labels and
  the number of points, without a folder. The trainer (TR-K2) uses this.
- Nothing in this family imports scikit-learn, PyTorch or `wand_train`.

**Acceptance criteria.**

- [x] For a small model whose values are set by hand (three labels, a few
      support vectors, a small number of points), the decision values and the
      probabilities equal values computed by hand in the test, for `rbf`,
      `poly` and `linear`.
- [x] For a model with two labels (one pair), the probabilities equal values
      computed by hand.
- [x] The probabilities sum to 1 (to 1e-6), also for inputs that make the
      scores very large (no overflow), and the label and confidence follow
      `TR-L2`.
- [x] Batch and single predictions agree.
- [x] `load` of a saved folder finds the family with no explicit registration.
- [x] Each invalid `model.npz` in the list above is rejected with a message
      that names the problem (one test each).
- [x] A file that holds a pickled object array is rejected, and no pickle is
      ever loaded.
- [x] With `sklearn` made unimportable in the test (setting
      `sys.modules["sklearn"]` to `None`), a model loads and predicts.
- [x] A classifier built from arrays in memory predicts the same as one loaded
      from a folder holding the same arrays.

**Implementation notes.** `wand_core/classifiers/svm.py`, modelled on
`classifiers/mlp.py`; import it in `wand_core/classifiers/__init__.py` so that
it registers itself, and export the class. Tests in
`lib/tests/test_classifiers_svm.py`; write the folder in the test with numpy
and `json`, not with the trainer. Read scalar arrays with `.item()` after
checking that their shape is `()`.

### TR-K2 SVM trainer

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3, TR-K1
- **Requirements**: R3.1, R3.2, R3.4, R3.6, R3.7, N1, N2, N3, N5
- **Design**: Svm 3, 4, 7; TD 6

**Description.** The trainer of the `svm` family, a subclass of the trainer
base (`TR-A3`), and its registration with the command line.

*Hyperparameters.* Names are snake case in Python and camel case in
definition files (`calibration_c` and `calibrationC`; `Svm` 3.4). `validate`
fills in the defaults and rejects an unknown name, a wrong kind and an
out-of-range value, naming the hyperparameter, as `TR-A3` requires.

| Name | Kind | Default | Minimum | Maximum or choices |
|---|---|---|---|---|
| `kernel` | choice | `rbf` | | `rbf`, `poly`, `linear` |
| `c` | float | 10.0 | 0.001 | 1000 |
| `gamma` | float | 0.005 | 0.00001 | 10 |
| `degree` | int | 3 | 2 | 5 |
| `coef0` | float | 1.0 | 0 | 10 |
| `tolerance` | float | 0.001 | 0.00001 | 0.1 |
| `max_iterations` | int | 1000000 | 1000 | 10000000 |
| `calibration_c` | float | 1.0 | 0.001 | 1000 |
| `calibration_folds` | int | 5 | 2 | 10 |

*Training* (`Svm` 3.3, 4), on the training set the trainer is given. The
solver is scikit-learn's `SVC` with `decision_function_shape="ovo"` and the
values `kernel`, `C=c`, `gamma`, `degree`, `coef0`, `tol=tolerance` and
`max_iter=max_iterations`; its probability option is not used (it is
deprecated).

1. Compute the mean and standard deviation of every input from the training
   set. Replace a deviation below 1e-12 with 1. Scale the training set with
   them; the evaluation set is scaled by the classifier at prediction.
2. Calibration folds: a stratified split of the training set into `folds`
   parts, shuffled with the seed, where `folds` is the smaller of
   `calibration_folds` and the number of gestures of the rarest label. If a
   label has fewer than 2 gestures, training fails with a clear error. Keep
   the fold number of every training row so tests can inspect it.
3. For each fold, train an `SVC` on the other folds and take its decision
   values on the fold (a two-label `decision_function` gives one column;
   make it a column of a 2-D array). Every training row thus gets out-of-fold
   decision values.
4. Fit a scikit-learn `LogisticRegression` with the L2 penalty of
   `C=calibration_c` and `max_iter=1000` on the out-of-fold decision values
   and the labels. scikit-learn 1.10 deprecates `C` for `alpha = 1 / C`, which
   gives the same results, and needs Python 3.12; pass `alpha` when the
   installed version accepts it, otherwise `C`. Its
   classes must equal the trainer's label order (sorted label ids). With more
   than two labels, `calibrationWeights` is its `coef_` transposed and
   `calibrationBiases` its `intercept_`. With two labels, `coef_` has one row
   `w` and `intercept_` one value `b`: `calibrationWeights` is a `P` by 2
   array whose first column is zeros and second column `w`, and
   `calibrationBiases` is `[0, b]`, which gives the same probabilities.
   `calibration_log_loss` is the log loss (`metrics.log_loss`) of its
   probabilities on the out-of-fold decision values.
5. Train the final `SVC` on the whole scaled training set. The arrays of
   `TR-K1` are its `support_vectors_`, `n_support_`, `dual_coef_` and
   `intercept_` (the public attributes, which `TR-K1` reproduces), the
   kernel values from the hyperparameters, and the calibration of step 4.
6. Build the library's SVM classifier from the arrays (`TR-K1`).
   `predict_probabilities` of the trainer calls that classifier, so the
   metrics and the timing (`time_per_gesture_ms`) describe what inference
   computes.

A fit has reached the iteration limit when the solver's `fit_status_` is not
0; count these fits over steps 3 and 5. Silence the solver's convergence
warning, since the metric reports it.

*Saving.* `write_model` writes `model.npz` as `TR-K1` describes, with
`np.savez` and no pickled objects. `classifier.json` is written by the base
with `family` `svm` and, from the model store, the hyperparameter values.

*Metrics.* Metric names are snake case (for example `log_loss`). Besides the
standard metrics: `macro_precision` and `macro_recall` (`Svm` 4: averaged over
the labels present in the evaluation set; a label never predicted has a
precision of 0), `support_vector_count`, `calibration_log_loss` and
`iteration_limit_hits`. Add `macro_precision` and `macro_recall` as functions
beside `macro_f1` in the metrics module, so that other families can use them;
they do not become standard metrics.

*Reproducibility.* The solver makes no random choices; the calibration folds
use the run's seed. The same training set, hyperparameters and seed give
identical arrays on one machine.

*Registration.* The trainer is registered in `trainers/builtin.py`, whose
`register_builtin_families` is called by `main()` in `cli.py` at startup, so
that `explore` and `train` can use the family named in a definition. The
library registers its own loader when `wand_core.classifiers` is imported
(`TR-K1`). scikit-learn is imported when a model is fitted, not when
`wand-train` starts.

**Acceptance criteria.**

- [x] The defaults, and each unknown name, wrong kind and out-of-range value
      above, behave as `TR-A3` requires (one test for each kind of error).
- [x] The means and deviations come from the training set given: with an
      evaluation set whose values differ greatly from the training set, the
      saved means equal those of the training set. A constant input is saved
      with deviation 1.
- [x] The calibration folds cover every training row once, are stratified
      (each label's count per fold differs by at most one), and the number of
      folds follows step 2; training with two different evaluation sets gives
      identical arrays.
- [x] A label with a single gesture is rejected with a clear error.
- [x] On a synthetic set of distinct shapes, the trained SVM reaches high
      accuracy (a threshold stated in the test, far above chance), for each
      kernel.
- [x] The classifier's decision values equal the solver's `decision_function`
      to 1e-8, for two labels and for three or more.
- [x] Two runs with the same seed give identical saved arrays.
- [x] `macro_precision` and `macro_recall` equal hand-computed values for a
      small case, including a label that is never predicted;
      `support_vector_count` equals the rows of `supportVectors`;
      `iteration_limit_hits` is 0 on the synthetic set and at least 1 when
      `fit` is called directly with `max_iterations` of 1.
- [x] The saved folder loads with the library's `load`, with `sklearn` made
      unimportable, and predicts the same probabilities as the trainer (to
      1e-5), the probabilities sum to 1, and `model.npz` loads with pickling
      disabled.
- [x] `wand-train` knows the family `svm` without a test registering it, next
      to `mlp`.
- [x] `scikit-learn` is declared in `training/pyproject.toml` (added with
      `uv add --package wand-train "scikit-learn>=1.6"`), `uv.lock` is up to
      date, and the tests of the whole repository pass.
- [x] The tests use small data and run in seconds.

**Implementation notes.** `wand_train/trainers/svm.py`; register it in
`trainers/builtin.py`. Use `StratifiedKFold(n_splits=folds, shuffle=True,
random_state=seed)`. Keep the final solver on the trainer (for the decision
value test). Tests in `training/tests/test_svm_trainer.py`, with the synthetic
dataset helper of `TR-A1` (`write_synthetic_dataset`) and small random
problems, as in `test_mlp_trainer.py`.

### TR-K3 SVM experiment definitions

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-K2, TR-A5, TR-A6
- **Requirements**: R4, N4
- **Design**: Svm 6; TD 7

**Description.** The two experiment definitions of the family, and a test that
they work with the framework.

- `experiments/svm/svm-coarse.json`: exactly the definition in `Svm` 6
  (`kFold` with 5 folds, comparator `byMetric` on `log_loss` with direction
  `min`, `kernel` `rbf` and `poly`, `c` a log range from 0.1 to 100 with a
  count of 4 and `gamma` a log range from 0.0001 to 0.1 with a count of 4).
  It enumerates 32 candidates.
- `experiments/svm/svm-fine.json`: `kFold` with 5 folds, the same comparator,
  `kernel` ["rbf"], `c` a log range from 3 to 30 with a count of 3, `gamma` a
  log range from 0.002 to 0.01 with a count of 3 and `calibrationC`
  [0.1, 1, 10]. It enumerates 27 candidates. As `Svm` 6 provides, TR-V2
  edits it around the best candidate of the coarse run on the real data; it
  then still enumerates 27 candidates.

Metric names in comparator settings are snake case (`log_loss`).

**Acceptance criteria.**

- [x] Both files load with the definitions loader, their `name` equals the file
      name, and they enumerate 32 and 27 candidates.
- [x] Every candidate of both definitions passes the SVM trainer's validation.
- [x] A copy of `svm-coarse` with its space cut to two candidates and 2 folds
      runs through `wand-train explore` on a synthetic training set and leaves
      the files of `TD` 8 with a ranking.
- [x] `wand-train train` on that run trains the best candidate and leaves the
      model and report of `TD` 10, and the model loads in the library.
- [x] The tests need no real dataset and run in seconds.

**Implementation notes.** The test lives in
`training/tests/test_svm_experiments.py`, modelled on
`test_mlp_experiments.py`. The reduced definition can be written to a
temporary folder by the test, from the committed file. Running the real
definitions on real data is `TR-V2`.

## 12. Logistic regression family tasks

Logistic regression is the third real family. Its design is `Lr`
(`training/docs/family-logreg.md`); the group letter is `G`, for logistic,
because `L` is the library group. The classifier in the library comes first,
because the trainer saves what it loads and predicts with it. Array names in
`model.npz` are camel case; Python variables are snake case.

### TR-G1 Logistic regression classifier

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-L2
- **Requirements**: R3.5, N6
- **Design**: Lr 3.2, 7; Lib 13

**Description.** The library side of the `logreg` family in `wand-core`: load
a saved model and predict with numpy only.

A saved model is a folder with `classifier.json` (family `logreg`) and
`model.npz` (`Lr` 7). With `L` labels (the labels of `classifier.json`, `L`
at least 2) and `N` inputs (190 for the default 64 points; in general the
normalized gesture's size for the classifier's `points`), `model.npz` holds
these arrays and nothing else:

| Array | Shape | Content |
|---|---|---|
| `means`, `deviations` | `N` | Scaling; deviations are never zero |
| `weights` | `N` by `L` | One column per label |
| `biases` | `L` | One per label |

For a batch of normalized gestures the classifier computes
`scaled = (gestures - means) / deviations`, then
`scores = scaled @ weights + biases`, then a softmax that subtracts the row
maximum first, so that large values do not overflow. It returns
probabilities as `Classifier.predict_probabilities` requires (`TR-L2`).

- The loader reads `model.npz` with pickling disabled, and rejects with a
  clear `InvalidClassifierFileError` that names the problem: a missing file,
  a missing array, an array of the wrong shape, a non-numeric array, a
  deviation of zero, and fewer than two labels.
- The family registers its loader when `wand_core.classifiers` is imported.
- The classifier can also be built directly from the arrays, the labels and
  the number of points, without a folder. The trainer (TR-G2) uses this.
- Nothing in this family imports scikit-learn, PyTorch or `wand_train`.

**Acceptance criteria.**

- [x] For a small model whose values are set by hand (three labels, a small
      number of points), the probabilities equal values computed by hand in
      the test; also for two labels.
- [x] The probabilities sum to 1 (to 1e-6), also for inputs that make the
      scores very large (no overflow), and the label and confidence follow
      `TR-L2`.
- [x] Batch and single predictions agree.
- [x] `load` of a saved folder finds the family with no explicit
      registration.
- [x] Each invalid `model.npz` in the list above is rejected with a message
      that names the problem (one test each), and a pickled object array is
      rejected.
- [x] With `sklearn` made unimportable in the test, a model loads and
      predicts.
- [x] A classifier built from arrays in memory predicts the same as one
      loaded from a folder holding the same arrays.

**Implementation notes.** `wand_core/classifiers/logreg.py`, modelled on
`classifiers/svm.py`; import it in `wand_core/classifiers/__init__.py` so
that it registers itself, and export the class. Tests in
`lib/tests/test_classifiers_logreg.py`; write the folder in the test with
numpy and `json`, not with the trainer.

### TR-G2 Logistic regression trainer

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3, TR-G1
- **Requirements**: R3.1, R3.2, R3.4, R3.6, R3.7, N1, N2, N3, N5
- **Design**: Lr 3, 4, 7; TD 6

**Description.** The trainer of the `logreg` family, a subclass of the
trainer base (`TR-A3`), and its registration with the command line.

*Hyperparameters.* Names are snake case in Python and camel case in
definition files (`max_iterations` and `maxIterations`; `Lr` 3.3).
`validate` fills in the defaults and rejects an unknown name, a wrong kind
and an out-of-range value, naming the hyperparameter, as `TR-A3` requires.

| Name | Kind | Default | Minimum | Maximum |
|---|---|---|---|---|
| `c` | float | 1.0 | 0.0001 | 1000 |
| `tolerance` | float | 0.0001 | 0.0000001 | 0.01 |
| `max_iterations` | int | 1000 | 50 | 100000 |

*Training* (`Lr` 4), on the training set the trainer is given:

1. Compute the mean and standard deviation of every input from the training
   set. Replace a deviation below 1e-12 with 1. Scale the training set.
2. Fit scikit-learn's `LogisticRegression` (the default `lbfgs` solver,
   multinomial) with the L2 penalty of `C=c`, `tol=tolerance` and
   `max_iter=max_iterations`. scikit-learn 1.10 deprecates `C` for
   `alpha = 1 / C`; use the helper `calibration_penalty` of the SVM trainer,
   which passes whichever the installed version accepts. Its classes must
   equal the trainer's label order (sorted label ids); a label missing from
   the training set is an error.
3. With more than two labels, `weights` is `coef_` transposed and `biases`
   is `intercept_`. With two labels, `coef_` has one row `w` and
   `intercept_` one value `b`: `weights` has a first column of zeros and a
   second column `w`, and `biases` is `[0, b]`.
4. Build the library's classifier from the arrays (`TR-G1`).
   `predict_probabilities` of the trainer calls that classifier, so the
   metrics and the timing describe what inference computes.

The fit has reached the iteration limit when `n_iter_` equals
`max_iterations`. Silence the solver's convergence warning, since the metric
reports it.

*Saving.* `write_model` writes `model.npz` with `np.savez` and no pickled
objects. `classifier.json` is written by the base.

*Metrics.* Metric names are snake case (for example `log_loss`). Besides the
standard metrics: `macro_precision`, `macro_recall` (the functions of the
metrics module), `iterations_run` and `iteration_limit_hits`.

*Registration.* The trainer is registered in `trainers/builtin.py`, whose
`register_builtin_families` is called by `main()` in `cli.py` at startup.
The library registers its own loader when `wand_core.classifiers` is
imported (`TR-G1`). scikit-learn is imported when a model is fitted, not
when `wand-train` starts.

**Acceptance criteria.**

- [x] The defaults, and each unknown name, wrong kind and out-of-range value
      above, behave as `TR-A3` requires.
- [x] The means and deviations come from the training set given; a constant
      input is saved with deviation 1.
- [x] On a synthetic set of distinct shapes, the model reaches high accuracy
      (a threshold stated in the test).
- [x] The classifier's probabilities equal the solver's `predict_proba` to
      1e-6, for two labels and for three or more.
- [x] Two runs give identical saved arrays.
- [x] `iterations_run` and `iteration_limit_hits` are reported;
      `iteration_limit_hits` is 1 when `fit` is called directly with a limit
      the solver reaches.
- [x] The saved folder loads with the library's `load`, with `sklearn` made
      unimportable, and predicts the same probabilities as the trainer.
- [x] `wand-train` knows the family `logreg` without a test registering it.
- [x] The tests use small data and run in seconds, and the tests of the
      whole repository pass.

**Implementation notes.** `wand_train/trainers/logreg.py`; register it in
`trainers/builtin.py`. Keep the fitted solver on the trainer for the tests.
Tests in `training/tests/test_logreg_trainer.py`, modelled on
`test_svm_trainer.py`. scikit-learn is already a dependency of the training
tool.

### TR-G3 Logistic regression experiment definitions

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-G2, TR-A5, TR-A6
- **Requirements**: R4, N4
- **Design**: Lr 6; TD 7

**Description.** The two experiment definitions of the family, and a test
that they work with the framework.

- `experiments/logreg/logreg-coarse.json`: `kFold` with 5 folds, comparator
  `byMetric` on `log_loss` with direction `min`, `c` a log range from 0.0001
  to 1000 with a count of 8. It enumerates 8 candidates.
- `experiments/logreg/logreg-fine.json`: the same validation and comparator,
  `c` a log range from 0.1 to 10 with a count of 7. It enumerates 7
  candidates. TR-V2 edits it around the best candidate of the coarse run.

**Acceptance criteria.**

- [x] Both files load with the definitions loader, their `name` equals the
      file name, and they enumerate 8 and 7 candidates.
- [x] Every candidate of both definitions passes the trainer's validation.
- [x] A copy of `logreg-coarse` cut to two candidates and 2 folds runs
      through `wand-train explore` on a synthetic training set, and
      `wand-train train` on that run leaves a model that loads in the
      library.
- [x] The tests need no real dataset and run in seconds.

**Implementation notes.** The test lives in
`training/tests/test_logreg_experiments.py`, modelled on
`test_svm_experiments.py`.

## 13. Random forest family tasks

The random forest is the fourth real family. Its design is `Rf`
(`training/docs/family-forest.md`); the group letter is `R`, for random
forest. The classifier in the library comes first, because the trainer saves
what it loads and predicts with it. Array names in `model.npz` are camel
case; Python variables are snake case.

### TR-R1 Random forest classifier

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-L2
- **Requirements**: R3.5, N6
- **Design**: Rf 3.2, 7; Lib 13

**Description.** The library side of the `forest` family in `wand-core`: load
a saved forest and predict with numpy only.

A saved forest is a folder with `classifier.json` (family `forest`) and
`model.npz` (`Rf` 7). With `T` trees, `M` nodes in all, `L` labels (the
labels of `classifier.json`, `L` at least 2) and `N` inputs (190 for the
default 64 points; in general the normalized gesture's size for the
classifier's `points`), `model.npz` holds these arrays and nothing else:

| Array | Shape | Content |
|---|---|---|
| `roots` | `T` | Integers: node number of each tree's root |
| `features` | `M` | Integers: input of the node, -1 for a leaf |
| `thresholds` | `M` | Threshold of the node |
| `leftChildren` | `M` | Integers: left child, -1 for a leaf |
| `rightChildren` | `M` | Integers: right child, -1 for a leaf |
| `shares` | `M` by `L` | Label shares; every row sums to 1 |

For a batch of `B` normalized gestures the classifier:

1. Converts the gestures to single precision (`float32`), because the solver
   compares in single precision; the comparison with the (double) threshold
   is then made as the solver makes it.
2. Starts a `B` by `T` array of node numbers at the roots, and repeats until
   every entry is a leaf: for the entries that are not leaves, the gesture's
   value of the node's input is compared with the node's threshold; at most
   the threshold goes to the left child, above it to the right child.
3. Averages `shares` of the reached leaves over the trees. It returns
   probabilities as `Classifier.predict_probabilities` requires (`TR-L2`).

- The loader reads `model.npz` with pickling disabled, and rejects with a
  clear `InvalidClassifierFileError` that names the problem: a missing file,
  a missing array, an array of the wrong shape or kind, fewer than two
  labels, no trees, a root out of range, a leaf whose children are not both
  -1, an internal node whose input is out of range or whose children are not
  after it and before the next tree's root, and a `shares` row that is
  negative or does not sum to 1 (to 1e-6). These checks make every walk end
  at a leaf.
- The family registers its loader when `wand_core.classifiers` is imported.
- The classifier can also be built directly from the arrays, the labels and
  the number of points, without a folder. The trainer (TR-R2) uses this.
- Nothing in this family imports scikit-learn, PyTorch or `wand_train`.

**Acceptance criteria.**

- [x] For a small forest whose values are set by hand (two trees, three
      labels, a small number of points), the probabilities equal values
      computed by hand in the test, including a value equal to a threshold
      (which goes left); also for two labels.
- [x] The probabilities sum to 1 (to 1e-6), and the label and confidence
      follow `TR-L2`.
- [x] Batch and single predictions agree.
- [x] `load` of a saved folder finds the family with no explicit
      registration.
- [x] Each invalid `model.npz` in the list above is rejected with a message
      that names the problem (one test each), and a pickled object array is
      rejected.
- [x] With `sklearn` made unimportable in the test, a model loads and
      predicts.
- [x] A classifier built from arrays in memory predicts the same as one
      loaded from a folder holding the same arrays.

**Implementation notes.** `wand_core/classifiers/forest.py`, modelled on
`classifiers/svm.py`; import it in `wand_core/classifiers/__init__.py` so
that it registers itself, and export the class. Tests in
`lib/tests/test_classifiers_forest.py`; write the folder in the test with
numpy and `json`, not with the trainer.

### TR-R2 Random forest trainer

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-A3, TR-R1
- **Requirements**: R3.1, R3.2, R3.4, R3.6, R3.7, N1, N2, N3, N5
- **Design**: Rf 3, 4, 7; TD 6

**Description.** The trainer of the `forest` family, a subclass of the
trainer base (`TR-A3`), and its registration with the command line.

*Hyperparameters.* Names are snake case in Python and camel case in
definition files (`tree_count` and `treeCount`; `Rf` 3.3). `validate` fills
in the defaults and rejects an unknown name, a wrong kind and an
out-of-range value, naming the hyperparameter, as `TR-A3` requires.

| Name | Kind | Default | Minimum | Maximum or choices |
|---|---|---|---|---|
| `tree_count` | int | 300 | 10 | 2000 |
| `max_depth` | int | 0 | 0 | 100 |
| `min_samples_leaf` | int | 1 | 1 | 50 |
| `feature_fraction` | float | 0.07 | 0.005 | 1.0 |
| `criterion` | choice | `gini` | | `gini`, `entropy` |
| `bootstrap` | bool | true | | |

*Training* (`Rf` 4), on the training set the trainer is given. The solver is
scikit-learn's `RandomForestClassifier` with `n_estimators=tree_count`,
`max_depth` (`None` when `max_depth` is 0), `min_samples_leaf`,
`max_features=feature_fraction`, `criterion`, `bootstrap`,
`random_state=seed` and `n_jobs=-1`. Its classes must equal the trainer's
label order (sorted label ids); a label missing from the training set is an
error.

1. Fit the solver on the training set (the targets are label numbers).
2. Copy the nodes of its trees (`estimators_[k].tree_`) into the arrays of
   `TR-R1`, tree after tree, adding the tree's first node number to its
   child numbers. A leaf (`children_left` of -1) gets the input -1 and
   children -1. `shares` is the tree's `value` with each row divided by its
   sum.
3. Build the library's classifier from the arrays (`TR-R1`).
   `predict_probabilities` of the trainer calls that classifier, so the
   metrics and the timing describe what inference computes.

*Saving.* `write_model` writes `model.npz` with `np.savez` and no pickled
objects; the integer arrays are saved as `int32`. `classifier.json` is
written by the base.

*Metrics.* Metric names are snake case (for example `log_loss`). Besides the
standard metrics: `macro_precision`, `macro_recall` (the functions of the
metrics module), `node_count` (the length of `features`) and `mean_depth`
(the trees' `max_depth`, averaged).

*Registration.* The trainer is registered in `trainers/builtin.py`, whose
`register_builtin_families` is called by `main()` in `cli.py` at startup.
The library registers its own loader when `wand_core.classifiers` is
imported (`TR-R1`). scikit-learn is imported when a model is fitted, not
when `wand-train` starts.

**Acceptance criteria.**

- [x] The defaults, and each unknown name, wrong kind and out-of-range value
      above, behave as `TR-A3` requires.
- [x] On a synthetic set of distinct shapes, the forest reaches high
      accuracy (a threshold stated in the test).
- [x] The classifier's probabilities equal the solver's `predict_proba` to
      1e-9, for two labels and for three or more, and with `max_depth` set.
- [x] Two runs with the same seed give identical saved arrays; two seeds give
      different ones.
- [x] `node_count` equals the number of saved nodes, and `mean_depth` is
      reported.
- [x] The saved folder loads with the library's `load`, with `sklearn` made
      unimportable, and predicts the same probabilities as the trainer.
- [x] `wand-train` knows the family `forest` without a test registering it.
- [x] The tests use small data and run in seconds, and the tests of the
      whole repository pass.

**Implementation notes.** `wand_train/trainers/forest.py`; register it in
`trainers/builtin.py`. Keep the fitted solver on the trainer for the tests.
Tests in `training/tests/test_forest_trainer.py`, modelled on
`test_svm_trainer.py`, with small forests (a few trees). scikit-learn is
already a dependency of the training tool.

### TR-R3 Random forest experiment definitions

- **Type**: feat
- **Status**: Completed
- **Depends on**: TR-R2, TR-A5, TR-A6
- **Requirements**: R4, N4
- **Design**: Rf 6; TD 7

**Description.** The two experiment definitions of the family, and a test
that they work with the framework.

- `experiments/forest/forest-coarse.json`: `kFold` with 5 folds, comparator
  `byMetric` on `log_loss` with direction `min`, `treeCount` [100, 300],
  `minSamplesLeaf` [1, 3, 10], `featureFraction` a log range from 0.02 to
  0.3 with a count of 3, `criterion` ["gini", "entropy"]. It enumerates 36
  candidates.
- `experiments/forest/forest-fine.json`: the same validation and comparator,
  `treeCount` [300, 600, 1000], `minSamplesLeaf` [1], `featureFraction` a log
  range from 0.04 to 0.12 with a count of 3, `criterion` ["gini"]. It
  enumerates 9 candidates. TR-V2 edits it around the best candidate of the
  coarse run.

**Acceptance criteria.**

- [x] Both files load with the definitions loader, their `name` equals the
      file name, and they enumerate 36 and 9 candidates.
- [x] Every candidate of both definitions passes the trainer's validation.
- [x] A copy of `forest-coarse` cut to two candidates and 2 folds runs
      through `wand-train explore` on a synthetic training set, and
      `wand-train train` on that run leaves a model that loads in the
      library.
- [x] The tests need no real dataset and run in seconds.

**Implementation notes.** The test lives in
`training/tests/test_forest_experiments.py`, modelled on
`test_svm_experiments.py`.
