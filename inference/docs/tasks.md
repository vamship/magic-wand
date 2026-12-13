# Inference Application - Tasks

> **Version** 4 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document breaks the inference application into tasks. Each task has a
title, a description, acceptance criteria and implementation notes, and it
gives its type, its dependencies, and the requirements and design sections it
implements. A task is written so that someone who has not seen the rest of the
project can implement it from the task text, going to the referenced documents
for exact definitions.

After reading it you will know what has to be built, how each piece is judged
to be done, the order in which the pieces depend on each other, and where each
piece is specified. Section 4 shows that every part of the design is covered
by at least one task.

The application needs one change to the shared library (task INF-L1, patches and
excluding clicks in the color calibrator); the tracker, segmenter, normalizer,
classifier loading, motion calibrator, path renderer, frame sources and
profile loading already exist in `wand-core`. The first
release runs on the mock model (task INF-A2), so no trained model is needed
until the last task (INF-V3). The tasks that produce a trained model are in
`training/docs/tasks.md` (TR-V2).

The spell challenge (`requirements.md`, section 5) is a later iteration and has
no tasks yet.

## 2. How to use this document

### 2.1 Task format

Tasks follow the format in `docs/standards.md` section 1.1. The description
and the acceptance criteria are binding; the implementation notes are
suggestions.

- The **ID** of every task here starts with the component code `INF`
  (inference), which makes it unique across the repository.
- The **branch** of a task is named from its type, ID and title
  (`docs/standards.md` section 1.2). Task INF-A4, "Detector", of type `feat`
  is developed on `feat/inf-a4-detector`.
- The **definition of done** (`docs/standards.md` section 1.4) applies to every
  task.
- Tasks with no dependency between them can be done in parallel.

### 2.2 References

- **Req**: `inference/docs/requirements.md`
- **ID**: `inference/docs/design.md`
- **Lib**: `lib/docs/design.md`
- **DCD**: `data-collection/docs/design.md`
- **Arch**: `docs/architecture.md`

### 2.3 Technology and layout (suggested)

- Python 3.11 or later, managed with uv; `src` layout. The application
  `wand-infer` (imported as `wand_infer`, under `inference/src`) is a new
  workspace member. It uses `wand-core`, `fastapi` and `uvicorn` (the versions
  used by `data-collection/pyproject.toml`). Each task adds the dependencies
  it uses. It must not depend on `wand-train`, on scikit-learn or on a neural
  network library (N6). The reader of the training data for `patterns build`
  (`pyarrow`) is an optional dependency group, used by that command only.
- The Web UI follows `DCD` 4.1: Preact and htm from vendored files, no build
  step; the vendored files are copied from
  `data-collection/src/wand_collect/static` with their `VERSIONS.md`.
- Suggested module layout:

```text
config/
  inference.yaml  wands.yaml  actions.yaml  spell-patterns.json

inference/
  CLAUDE.md
  src/wand_infer/
    cli.py  settings.py  state.py  server.py
    catalog.py  detector.py  recognizer.py  trigger.py  spellbook.py
    engine.py   run.py   replay.py
    induction/  wands.py  attunement.py  training.py  practice.py  service.py
    static/     (the Web UI)
  tests/
```

### 2.4 Names used across tasks

Tasks use these names so independently built parts fit together. In Python the
fields are snake case; in JSON and YAML they are camel case
(`docs/standards.md`).

- **Gesture**: the timestamped tip positions of one finished gesture, as the
  library's segmenter reports them (`Lib` 8).
- **Prediction**: the library's prediction: `label`, `confidence` and
  `probabilities` in the classifier's label order (`Lib` 13).
- **Stages**: `gate`, `wand_shop`, `attunement`, `training_ground`,
  `practice_hall`, `spell_chamber` (`ID` 3.1).
- **Engine modes**: `track` and `detect` (`ID` 3.1).
- **Result kinds**: `recognized`, `ignored`, `discarded`. Discard reasons are
  the segmenter's (`too_long`, `too_short`, `too_small`, `tracking_lost`) and
  `busy` (`ID` 4.7).
- **Action**: `effect`, `color`, `text` and `sound` (`ID` 5.4).
- **Events**: `state`, `motion`, `action` (`ID` 5.1).
- **View coordinates**: positions as the wizard sees the live view: fractions
  of its width and height, the horizontal axis flipped when the view is
  mirrored (`ID` 3.4).

## 3. Summary

| ID | Task | Status |
|---|---|---|
| INF-D1 | Requirements | In progress |
| INF-D2 | Design | In progress |
| INF-D3 | Task list | In progress |
| INF-D4 | Architecture and glossary update | In progress |
| INF-F1 | Inference package and tooling | Completed |
| INF-A1 | Configuration | Completed |
| INF-A2 | Spell book and mock model | Completed |
| INF-A3 | Catalogs | Completed |
| INF-A4 | Detector | Completed |
| INF-A5 | Recognizer | Completed |
| INF-A6 | Application state | Completed |
| INF-A7 | Action trigger | Completed |
| INF-A8 | Capture engine | Completed |
| INF-A9 | Attunement | Completed |
| INF-A10 | Training Ground | Completed |
| INF-A11 | Induction service | Completed |
| INF-A12 | Run service | Completed |
| INF-A13 | Application server | Completed |
| INF-A14 | Models and replay commands | Completed |
| INF-U1 | Theme and shell | Completed |
| INF-U2 | Gate and Wand Shop pages | Completed |
| INF-U3 | Attunement page | Completed |
| INF-U4 | Training Ground page | Completed |
| INF-U5 | Practice Hall page | Completed |
| INF-U6 | Spell Chamber page | Completed |
| INF-U7 | Effects and sounds | Completed |
| INF-L1 | Patches and excluding clicks in the color calibrator | Completed |
| INF-A15 | Attunement game | Completed |
| INF-U8 | Attunement game page | Completed |
| INF-A16 | Attunement of five picks and five clicks | Completed |
| INF-A17 | Training with a guide line and the Bond | Completed |
| INF-U9 | Attunement page: found and alone | Completed |
| INF-U10 | Training page: guide line and Bond | Completed |
| INF-A18 | Bonding | Completed |
| INF-U11 | Bonding page | Completed |
| INF-A19 | Wand registry and name suggestions | Completed |
| INF-A20 | Wand calibration and the route | Completed |
| INF-U12 | Wand Shop: routing, keeping and registering | Completed |
| INF-V1 | End-to-end test | Completed |
| INF-V2 | Walkthrough with the mock model | In progress |
| INF-V3 | Real model | In progress |

Dependencies, in the order work can start:

```text
 INF-F1 --> INF-A1, INF-A4, INF-A5, INF-A6
 INF-A1 --> INF-A2 --> INF-A3
 INF-A1, INF-A5, INF-A6 --> INF-A7
 INF-A4, INF-A5, INF-A6 --> INF-A8
 INF-A6, INF-A8 --> INF-A9, INF-A10
 INF-A2, INF-A3, INF-A9, INF-A10 --> INF-A11
 INF-A3, INF-A7, INF-A8, INF-A11 --> INF-A12 --> INF-A13
 INF-A3, INF-A4, INF-A5, INF-A7 --> INF-A14
 INF-A13 --> INF-U1 --> INF-U2, INF-U3, INF-U4, INF-U5, INF-U6
 INF-U6 --> INF-U7
 INF-A9, INF-A11, INF-L1 --> INF-A15
 INF-U3, INF-U7, INF-A15 --> INF-U8
 INF-A15 --> INF-A16
 INF-A10 --> INF-A17
 INF-U8, INF-A16 --> INF-U9
 INF-U4, INF-A17 --> INF-U10
 INF-A17 --> INF-A18
 INF-U10, INF-A18 --> INF-U11
 INF-A11 --> INF-A19
 INF-A19, INF-A12 --> INF-A20
 INF-A19, INF-A20, INF-U11 --> INF-U12
 INF-A13, INF-A14 --> INF-V1
 INF-U2 to INF-U7, INF-V1 --> INF-V2
 INF-V2, TR-V2 (a trained model) --> INF-V3
```

## 4. Coverage of the design

| ID section | Tasks |
|---|---|
| 2 Components | INF-A2 to INF-A13, INF-U1 to INF-U7 |
| 3.1 The journey | INF-A11, INF-A12, INF-U1 |
| 3.2 Recognizing a gesture | INF-A4, INF-A5, INF-A7, INF-A8, INF-A12 |
| 3.1a The Wand Shop | INF-A19, INF-A20, INF-U12 |
| 3.3 The Attunement | INF-A9, INF-U3, INF-L1, INF-A15, INF-U8, INF-A16, INF-U9 |
| 3.4 The Bonding | INF-A10, INF-U4, INF-A17, INF-U10, INF-A18, INF-U11 |
| 4.1 Web UI | INF-U1 to INF-U7 |
| 4.2 Application server | INF-A13 |
| 4.3 Application state | INF-A6 |
| 4.4 Run service | INF-A3, INF-A12 |
| 4.5 Induction service | INF-A9, INF-A10, INF-A11 |
| 4.6 Capture engine | INF-A8 |
| 4.7 Detector and recognizer | INF-A4, INF-A5 |
| 4.8 Spell book | INF-A2 |
| 4.9 Action trigger | INF-A7 |
| 5.1, 5.2 Events and HTTP | INF-A13 |
| 5.3 Command line | INF-F1, INF-A2, INF-A13, INF-A14 |
| 5.4 Configuration | INF-A1, INF-A2 |
| 6 Data | INF-A1, INF-A3, INF-A11 |
| 7 Testing | each task, INF-V1 to INF-V3 |

| Requirement | Tasks |
|---|---|
| R1 | INF-A3, INF-A12, INF-U2 |
| R2 | INF-A1, INF-A11, INF-U2, INF-A19, INF-A20, INF-U12 |
| R3 | INF-A9, INF-U3, INF-L1, INF-A15, INF-U8, INF-A16, INF-U9 |
| R4 | INF-A10, INF-A11, INF-U4, INF-A17, INF-U10, INF-A18, INF-U11 |
| R5 | INF-A2, INF-A11, INF-U5 |
| R6 | INF-A7, INF-A8, INF-A12, INF-U6, INF-U7 |
| R7 | INF-U1 to INF-U7 |
| R8 | INF-A1, INF-A2, INF-A13, INF-A14 |
| N1 | INF-A4, INF-A5 |
| N2 | INF-A5, INF-V3 |
| N3 | INF-A8, INF-V2 |
| N4 | INF-V2 |
| N5 | INF-A4, INF-A5, INF-A9, INF-A10, INF-A14, INF-V1 |
| N6 | INF-F1, INF-V1 |
| N7 | INF-V1 |

## 5. Documentation tasks

### INF-D1 Requirements

- **Type**: docs
- **Status**: In progress
- **Depends on**: none
- **Requirements**: all
- **Design**: none

**Description.** Write `inference/docs/requirements.md`.

**Acceptance criteria.**

- [ ] The document is reviewed and approved.

### INF-D2 Design

- **Type**: docs
- **Status**: In progress
- **Depends on**: INF-D1
- **Requirements**: all
- **Design**: all

**Description.** Write `inference/docs/design.md`.

**Acceptance criteria.**

- [ ] The document is reviewed and approved, and its To Do lists only items
      that cannot be decided before the application has run with people.

### INF-D3 Task list

- **Type**: docs
- **Status**: In progress
- **Depends on**: INF-D2
- **Requirements**: all
- **Design**: all

**Description.** Write this document.

**Acceptance criteria.**

- [ ] Every requirement and design section is covered (section 4).
- [ ] The document is reviewed and approved.

### INF-D4 Architecture and glossary update

- **Type**: docs
- **Status**: In progress
- **Depends on**: INF-D2
- **Requirements**: all
- **Design**: none

**Description.** Update `docs/architecture.md`, `docs/glossary.md` and
`README.md` for the inference application: the inference section points to the
requirements and design, the configuration section adds `inference.yaml`,
`wands.yaml`, `actions.yaml` and `spell-patterns.json`, and the To Do items
that the design settles are removed. The glossary gains the terms induction,
strictness, spell pattern and mock model. Versions are increased.

**Acceptance criteria.**

- [ ] Architecture, glossary and README agree with the inference design.
- [ ] The documents are reviewed and approved.

## 6. Foundation tasks

### INF-F1 Inference package and tooling

- **Type**: chore
- **Status**: Completed
- **Depends on**: none
- **Requirements**: N6
- **Design**: ID 5.3; Arch 6; `docs/standards.md` 2

**Description.** Create the package so every later task starts from a working,
linted, tested workspace. `inference` becomes a member of the uv workspace with
the package name `wand-infer`, the import name `wand_infer` and the command
`wand-infer`. The command prints usage and has the sub-commands of `ID` 5.3
(`serve`, `models`, `replay`, `patterns build`) as shells that print "not
implemented yet" and exit with status 2. The component gets its own
instructions file.

**Acceptance criteria.**

- [x] `uv sync` succeeds, and `uv.lock` is up to date and committed.
- [x] The root `pyproject.toml` lists `inference` as a workspace member and a
      dependency, adds `wand_infer` to the first-party packages of the import
      sorting rule and `inference/tests` to the test paths.
- [x] `inference/pyproject.toml` declares `requires-python` as 3.11 or later
      and depends on `wand-core` through the workspace, and on no training
      package.
- [x] `uv run wand-infer --help` lists the sub-commands; each one's `--help`
      works.
- [x] `uv run pytest`, `uv run ruff format --check` and `uv run ruff check`
      pass, with at least one placeholder test in `inference/tests`.
- [x] `inference/CLAUDE.md` exists. Like the other components' instructions
      files it states the role, the task and the process, and points to
      `inference/docs/` and the root documents.

**Implementation notes.**

- Use `argparse` with sub-parsers in `cli.py`; `main()` is the entry point in
  `[project.scripts]`.
- Model `inference/CLAUDE.md` on `training/CLAUDE.md`.

## 7. Application tasks

### INF-A1 Configuration

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-F1
- **Requirements**: R2.2, R6.6, R8.5, R8.7
- **Design**: ID 5.4, 6

**Description.** Load and validate `config/inference.yaml` (with its
`inference.local.yaml` override), `config/wands.yaml` and
`config/actions.yaml`, and ship default versions of all three. Loading returns
typed settings objects. Keys are camel case in the files and snake case in
Python (`docs/standards.md` 4). The keys, defaults and rules are those of `ID`
5.4, including the table of default actions for the labels of
`config/labels.yaml`. `wands.yaml` ships with two wands: orange, whose vision
settings are those of `config/vision.yaml` (so it names none), and yellow, whose
vision settings are those of `config/profiles/mac-camera-yellow.yaml`.

**Acceptance criteria.**

- [x] With no `inference.yaml`, every default of `ID` 5.4 applies; values in
      the local file replace values of the main one, key by key.
- [x] Each of these fails with an error that names the file and the key: a
      missing `strictness`, a strictness or range bound outside 0 to 1, a
      range whose `min` is not below its `max`, an unknown effect, an unknown
      sound preset, a color that is not a hex color, a wand with no `id` or a
      duplicate `id`, an unknown vision key in a wand, an unknown key anywhere,
      and a `historySize` below 1.
- [x] A helper, given a list of label ids, returns warnings for labels with no
      entry in the actions and for entries whose id is not a label.
- [x] The shipped files load; the actions cover every label of the shipped
      `labels.yaml`; the orange wand's settings equal the defaults and the
      yellow wand's equal the yellow profile's vision settings.

**Implementation notes.**

- Reuse the library's YAML reading and merging helpers (`wand_core.settings`)
  and the validation style of the other settings.

### INF-A2 Spell book and mock model

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A1
- **Requirements**: R5.2, R8.4
- **Design**: ID 4.8, 5.3, 5.4

**Description.** The Spell Book of `ID` 4.8. (1) Reading and validating
`config/spell-patterns.json`: for each label id its `steps` (63 pairs) and
`durationS`, with the `fingerprint` and the `normalization` settings; a file
whose normalization differs from the library's is refused. (2) A function that
gives each pattern as points to draw (the cumulative path of the steps, scaled
to fit a unit square, with the aspect kept). (3) The mock model, a classifier of
the library's interface (`Lib` 13) built from the patterns: for a normalized
gesture it computes the distance between the gesture's (dx, dy) steps and each
pattern's, and returns probabilities from a softmax of the negative distances,
with a temperature chosen so that a gesture equal to a pattern gets a
confidence of at least 0.9 for it. (4) The command
`wand-infer patterns build [--training-data <folder>]`, which reads
`training-data/gestures.parquet` and, for each label, picks the sample whose
steps (the shape, not the duration) are closest (Euclidean) to the label's
mean, and writes the
file with the training data's fingerprint. The reader of the parquet file
(`pyarrow`) is an optional dependency group, and only this command imports it.
Run the command once on the repository's training data and commit the file.

**Acceptance criteria.**

- [x] The committed `config/spell-patterns.json` has an entry for every label
      of `config/labels.yaml`, and its fingerprint equals that of the committed
      `training-data/gestures.json`.
- [x] `patterns build` on a small synthetic training data file (written by the
      test) picks, for each label, the sample nearest the mean, and writes a
      file that the reader accepts.
- [x] A patterns file with another normalization version, with a missing
      label, or with a wrong number of steps is refused with a message that
      names the problem.
- [x] For every pattern, the mock gives the pattern's own label the highest
      probability, at least 0.9; the probabilities sum to 1; a batch gives the
      same predictions as single gestures; random steps give a confidence
      below 0.9.
- [x] The points to draw of a pattern fit the unit square and start where the
      path starts.
- [x] Importing the application's modules, other than the command, does not
      import `pyarrow` (a test checks this).

### INF-A3 Catalogs

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A1, INF-A2
- **Requirements**: R1.1, R1.2, R2.1
- **Design**: ID 4.4

**Description.** The lists the Gate and the Wand Shop show. Cameras come from
the library's camera listing, read once and read again only when asked. Models
are the folders `<modelsLocation>/<family>/<model id>/` that hold a
`classifier.json`, plus the mock model, always listed, with family `mock` and a
flag that marks it as a mock. For each model the catalog gives the family, the
id, the label ids, the test accuracy from the saved metrics summary (absent
when there is none) and whether it is usable. Usability is decided by loading
the classifier with the library, which checks the format and the normalization;
an unusable model carries the reason. Profiles are the files of
`config/profiles/`, listed by name. Wands are those of `wands.yaml`.

**Acceptance criteria.**

- [x] A folder of synthetic classifiers (written by the test, in the format of
      `Lib` 13) lists each with the right family, id, labels and accuracy.
- [x] A classifier with an unknown format version, one with normalization
      settings that differ from the library's, and one with a missing model
      file are each listed as unusable, with different, readable reasons; they
      do not stop the listing.
- [x] The mock is listed first, usable and marked as a mock, with a models
      folder that does not exist and with one that does.
- [x] Profiles list by name from a temporary config folder; a folder with no
      profiles gives an empty list.
- [x] A camera listing is read once, and again only after a refresh (tested
      with a fake lister that counts calls).

### INF-A4 Detector

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-F1
- **Requirements**: R6.1, R6.7, N1, N5
- **Design**: ID 4.7, 3.2

**Description.** The Detector chains the library's tracker and segmenter with
a set of vision and motion settings. One call takes a frame and returns a
detection of the tip, a motion reading (tip position, speed, moving or idle,
the start and end thresholds) and a report: nothing, a finished gesture, or a
discard reason. The segmenter can be switched off and on (the `track` and
`detect` modes). The settings can be replaced between frames. The Detector can
produce the detection mask of the last frame. It opens no camera, starts no
thread and draws nothing.

**Acceptance criteria.**

- [x] Synthetic frames of a colored disc that rests, moves along a path and
      rests give one gesture whose positions follow the path; the motion
      readings change from idle to moving and back.
- [x] Each discard reason (`too_short`, `too_long`, `too_small`,
      `tracking_lost`) is produced by a synthetic input made for it.
- [x] While the segmenter is off, no gesture is reported and the tip is still
      detected; after switching on, motion is reported again.
- [x] Replacing the vision settings between two frames changes what is
      detected from the next frame on.
- [x] The Detector contains no tracking or segmentation logic of its own: it
      calls `wand_core` (checked by review).
- [x] The mask of the last frame is available and has the frame's size.

**Implementation notes.**

- The library's own tests have helpers for synthetic frames and positions
  (`wand_core.testing`); use them.

### INF-A5 Recognizer

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-F1
- **Requirements**: R6.1, N1, N2, N5
- **Design**: ID 4.7, 3.2

**Description.** The Recognizer holds a loaded classifier. A synchronous step
takes a gesture, normalizes it with the library's normalizer, predicts, and
returns the prediction and the time the two steps took in milliseconds. A
worker thread with a queue of four gestures runs that step for each gesture
submitted and passes each answer to a callback. Submitting never blocks. If
the queue is full, the gesture is not queued and the callback is told it was
dropped as `busy`. Stopping the worker waits for the thread to end.

**Acceptance criteria.**

- [x] With a fake classifier returning known probabilities, a submitted
      gesture produces the expected prediction, once, and the time is
      positive.
- [x] The classifier is given the library's normalized gesture of the
      submitted positions (compared with a direct call of the normalizer).
- [x] Gestures are answered in the order they were submitted.
- [x] With a classifier that blocks until released, filling the queue makes the
      next submission return at once and be reported as `busy`; releasing the
      classifier answers the queued gestures.
- [x] After stopping, the thread has ended and submitting reports an error.
- [x] An exception inside the classifier is reported through the callback as a
      failure and does not end the worker.

### INF-A6 Application state

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-F1
- **Requirements**: R1.5, R6.8
- **Design**: ID 4.3

**Description.** The Application State holds the fields of `ID` 4.3. Each
field has one owner, and a write by another component is refused (use
separate update methods for each owner). Every update is atomic, produces a
new immutable snapshot, and notifies subscribers with it. A snapshot converts
to a JSON-ready dictionary with camel case keys.

**Acceptance criteria.**

- [x] A new state has the defaults: stage `gate`, no model, no results,
      nothing reached.
- [x] Each owner can update its own fields and cannot update another's.
- [x] A subscriber receives one snapshot per update, in order; a snapshot taken
      earlier does not change after later updates.
- [x] Concurrent updates from several threads leave a consistent final state
      (a test with threads).
- [x] The dictionary form has camel case keys and contains every field.

### INF-A7 Action trigger

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A1, INF-A5, INF-A6
- **Requirements**: R6.2 to R6.6
- **Design**: ID 4.9

**Description.** The Action Trigger of `ID` 4.9. It is given the actions, the
labels of the model with their display names (from `config/labels.yaml`; an id
with no name is shown by the id), the history size, the strictness and the
threshold range. The threshold is the range's `min` plus the strictness times
the range's width. For a prediction at or above the threshold it builds a
recognized result (id, time, spell, display name, confidence, classification
time, and the confidence's position between the threshold and 1), adds it to
the history and announces the result and an `action` event through callbacks.
A prediction below the threshold only increments the ignored count. A discard
does nothing. It can change the strictness and send a preview of any spell's
action.

**Acceptance criteria.**

- [x] A confidence equal to the threshold is recognized; one just below is
      ignored and counted, with no event and no history entry.
- [x] Strictness 0 gives the range's `min` and 1 gives its `max`; a value
      outside 0 to 1 is refused.
- [x] A changed strictness applies to the next prediction and leaves earlier
      results as they were.
- [x] The position of the confidence is 0 at the threshold and 1 at a
      confidence of 1.
- [x] A recognized result gets the spell's entry, or the default for a spell
      with no entry; the action's text is the display name unless the entry
      sets one.
- [x] The history keeps the newest `historySize` results, newest first.
- [x] A preview sends an action event of kind `preview` and adds no result.

### INF-A8 Capture engine

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A4, INF-A5, INF-A6
- **Requirements**: R6.1, R6.7 to R6.9, R8.6, N3
- **Design**: ID 4.6, 3.2

**Description.** The Capture Engine owns a frame source and one thread that
runs the loop of `ID` 4.6, calling the Detector for each frame. It has the two
modes `track` and `detect`, set by command. It publishes the latest annotated
picture (the tip marker and the motion state; or the mask), mirrored when
requested, and the motion reading for each frame, with the tip position in
view coordinates and an optional extra (the orb) supplied by a hook. A
finished gesture goes to the Recognizer and a discard reason to a callback.
Every tip detection goes to a hook, and the latest raw frame can be requested.
It reads the settings from the state and applies them between frames. It
requests the configured mode, writes the delivered mode to the state, and
writes the measured frame rate about once a second. It reports a camera that
cannot open or that gives no frame for two seconds as a failure with a reason.
It is given a frame source, so tests use a fake one.

**Acceptance criteria.**

- [x] With a fake source of synthetic frames, the engine delivers the gesture
      to the Recognizer once, with the positions of the unmirrored frames,
      while the published picture is mirrored when `mirrorPreview` is set and
      not when it is off.
- [x] In `track` mode the same input produces no gesture while the picture and
      the tip marker go on; in `detect` mode gestures return.
- [x] A discard reason reaches its callback; every tip detection reaches the
      hook; the latest raw frame is the unannotated, unmirrored frame.
- [x] Changing the settings in the state changes the detection from the next
      frame.
- [x] A source that cannot open, and one that stops delivering frames,
      produce a failure with a reason, and the thread ends.
- [x] The measured frame rate of a fake source with known timestamps is within
      5% of the true value.
- [x] A blocked classifier does not delay the loop: the engine still processes
      frames.
- [x] Stopping the engine ends the thread and closes the source.

### INF-A9 Attunement

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A6, INF-A8
- **Requirements**: R3.1 to R3.6, N5
- **Design**: ID 3.3, 4.5

**Description.** The Attunement of `ID` 3.3 as a unit with no web code. It is
given the engine's hooks (latest raw frame and tip detections) and a way to
write vision settings, and it has the phases Pose, Clicking, Verify and Done.
Pose counts down three seconds and then freezes the latest raw frame. Each
click (in view coordinates, flipped to camera coordinates when the view is
mirrored) goes to the library's color calibrator with the frozen frame; the
derived vision settings are written to the state and the mask is kept. The
meter has the three parts of `ID` 3.3 with their shares and conditions. When
Clicks and Clean are full it enters Verify, in which Steady fills while the
tip is found in at least 90% of the frames over two consecutive seconds, and
resets when detection lapses. A new pose discards the clicks. Guidance texts
for each situation (not enough clicks, other regions, wand lost) are part of
the state, in the voice of `Req` R7.2.

**Acceptance criteria.**

- [x] Clicks on a synthetic disc of a color near the starting settings fill the
      Clicks part at five clicks, fill Clean, and enter Verify; the meter is
      the sum of the three parts with their shares.
- [x] A scene with a second disc of the same color keeps Clean empty, reports
      the number of other regions, and sets the guidance for it.
- [x] Clicks off the disc, on the background, leave the meter low and do not
      raise Clean.
- [x] In Verify, a tip detected in 90% of the frames for two seconds of frame
      time fills Steady and ends in Done; a lapse resets it (tested with
      synthetic timestamps, not real time).
- [x] A new pose discards the clicks and the mask and returns to Pose.
- [x] A click is flipped horizontally when the view is mirrored, and the
      calibrator is given the camera's coordinates.
- [x] The vision settings in the state after Done equal those the library's
      calibrator returns for the same frame and clicks.

### INF-A10 Training Ground

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A6, INF-A8
- **Requirements**: R4.1 to R4.5, N5
- **Design**: ID 3.4, 4.5

**Description.** The Training Ground of `ID` 3.4 as a unit with no web code.
It is given the engine's tip detections and the mirror setting, and it has the
steps Still and Follow. It computes the orb's position in view coordinates for
every frame from the time since the step began: at the center for Still; for
Follow, a smooth closed curve over most of the view (a Lissajous figure with
frequencies in the ratio 2 to 3 is suitable) traversed for 14 seconds with its
speed rising from about 0.3 to about 1.2 frame-heights per second. It converts
the tip to view coordinates, and decides whether it is on the orb (within 0.12
frame-heights in Still, 0.15 in Follow; the distance is in frame-heights, so
the horizontal difference is scaled by the aspect ratio). Still collects the
positions while on the orb and discards them if the tip is off the orb for
more than half a second; it ends after three seconds collected. Follow
collects throughout and succeeds when the tip was on the orb at least 60% of
the time, and otherwise reports that the orb escaped and can be repeated. When
both have succeeded, the speeds of the two collections go to the library's
motion calibrator, the proposal becomes the motion settings in the state, and
the two readings (steadiness from the idle speed, swiftness from the start
speed) are recorded. A step that sees no tip for two seconds reports that the
wand was not found.

**Acceptance criteria.**

- [x] The orb is at the center during Still, and its speed in Follow rises from
      about 0.3 to about 1.2 frame-heights per second (measured on its
      positions, within 20%); it stays inside the view.
- [x] Synthetic tip positions that rest on the orb complete Still after three
      seconds of frame time; leaving the orb for more than half a second
      restarts the collection.
- [x] Synthetic positions that follow the orb complete Follow; positions that
      ignore it end it with the escaped message and allow a repeat; no tip for
      two seconds gives the not-found message.
- [x] The motion settings in the state equal the library's calibrator's on the
      same two speed lists.
- [x] The tip is flipped to view coordinates when the view is mirrored, and
      the orb is given in view coordinates.

### INF-A11 Induction service

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A2, INF-A3, INF-A9, INF-A10
- **Requirements**: R1.3, R2.2, R4.6, R5.1 to R5.5
- **Design**: ID 4.5, 3.1

**Description.** The Induction Service of `ID` 4.5 joins the Wand Shop, the
Attunement, the Training Ground and the Practice Hall. It owns the Settings
field, which starts as the defaults of `vision.yaml` and `motion.yaml`. Choosing
a wand records it, replaces the vision settings with the wand's over the
defaults, and invalidates the later calibration stages. It starts, restarts and
reads the Attunement and the Training Ground, and moves the engine's mode as
`ID` 3.1 says. It saves the settings in force as a profile through the library
(the data collection format) under a name given, and loads a profile into the
settings; a name that holds a path separator, or an empty one, is refused. In
the Practice Hall it keeps the chosen spell and, for each prediction passed to
it, records the confidence given to the chosen spell and the spell the
classifier favored; with no spell chosen it records nothing. It ensures that
re-entering a stage starts it afresh and keeps the settings of the others.

**Acceptance criteria.**

- [x] Choosing the yellow wand yields vision settings equal to the wand's over
      the defaults, and a later wand choice invalidates the Attunement and the
      Training Ground results.
- [x] A saved profile loads back to the same settings, and the library's
      profile loader (used by data collection) reads the file.
- [x] A name with a path separator or an empty name is refused; no file is
      written.
- [x] Loading a profile sets both settings and marks the three calibration
      stages as reached.
- [x] A prediction in the Practice Hall with a chosen spell records its
      confidence and the favored spell; with none chosen, nothing.
- [x] Re-entering the Attunement discards its clicks and keeps the motion
      settings.

### INF-A12 Run service

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A3, INF-A7, INF-A8, INF-A11
- **Requirements**: R1.1 to R1.6, R6.7, R6.10, R8.6
- **Design**: ID 4.4, 3.1, 3.2

**Description.** The Run Service of `ID` 4.4. Begin takes a camera, a model id
(or the mock) and an optional profile, and validates in the order of the
design: the actions file, the model (the mock is built from the patterns), the
profile, the labels of the model against the actions (warnings), then it builds
the Detector, Recognizer and Action Trigger and opens the camera through the
engine. It warns when the delivered camera mode differs from the request. It
enters the Wand Shop, or the Practice Hall when a profile was given. Advance
and going back follow `ID` 3.1: a stage can be entered only when reached, going
back to a calibration stage starts it afresh, and going back to the Gate ends
the journey. Pause and resume switch the engine between `detect` and `track` in
the Spell Chamber. It routes each prediction to the Induction Service in the
Practice Hall and to the Action Trigger in the Spell Chamber, and counts a
discard in the Spell Chamber. A failure at any step leaves the Gate with the
failure reason and releases everything opened. A request that does not fit the
journey's state is refused with a reason.

**Acceptance criteria.**

- [x] A begin with the mock model and a fake camera reaches the Wand Shop; the
      state holds the model (marked as the mock), the selection and the
      warnings.
- [x] A begin with a profile reaches the Practice Hall with the three
      calibration stages reached.
- [x] Each failure (an invalid actions file, a missing profile, an unusable
      model, a camera that cannot open) leaves the Gate with its own reason, no
      thread running and no camera open.
- [x] A label of the model with no action entry gives a warning and does not
      stop the begin; a delivered camera mode that differs from the request
      gives a warning.
- [x] Advancing through all stages works; entering a stage not yet reached, a
      begin during a journey and a change of camera or model after beginning
      are refused.
- [x] Predictions reach the Induction Service in the Practice Hall and the
      Action Trigger in the Spell Chamber, and neither elsewhere.
- [x] Pause makes the same input produce no gesture; resume restores gestures;
      ending the journey returns to the Gate and closes the camera.

### INF-A13 Application server

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A12
- **Requirements**: R8.1, R8.7, R8.8, R6.3
- **Design**: ID 4.2, 5.1, 5.2

**Description.** The FastAPI application and the `wand-infer serve` command.
It serves the endpoints of `ID` 5.2 and the static Web UI files, sends the
state, `motion` and `action` events on the event stream as `ID` 4.2
describes, and streams the live video as MJPEG, encoding only while a browser
is connected. It listens on the configured host and port (local only by
default). `serve` accepts the options of `ID` 5.3. An invalid configuration
stops the start with a message naming the file and key. Until the Web UI
tasks are done the static folder holds a minimal placeholder page.

**Acceptance criteria.**

- [x] With the test client, every endpoint of `ID` 5.2 responds as described,
      including the errors for requests that do not fit the journey's state.
- [x] The event stream sends the snapshot first, then a snapshot after each
      state change; a slow client gets the newest snapshot, and `action`
      events are not dropped.
- [x] The `motion` events carry the tip position, and the orb in the Training
      Ground.
- [x] The video endpoint returns a multipart stream of JPEG frames while the
      camera is open, and `view=mask` returns the mask.
- [x] The frozen frame and the mask of the Attunement are served as pictures;
      `GET /api/spells` returns the name, color and pattern points of every
      spell of the model.
- [x] `uv run wand-infer serve --port 8123` listens on `127.0.0.1:8123` only.
- [x] An invalid `actions.yaml` makes `serve` exit with status 1 and a message
      with the file and key.

**Implementation notes.**

- The data collection server has the same streaming and event code
  (`DCD` 4.2); copy its approach, not its modules.

### INF-A14 Models and replay commands

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A3, INF-A4, INF-A5, INF-A7
- **Requirements**: R8.2, R8.3, N5
- **Design**: ID 5.3

**Description.** `wand-infer models` prints the catalog of models, one line
each: id, family, labels, accuracy and "usable" or the reason it is not (the
mock is marked). `wand-infer replay <video> --model <id> --profile <name>`
opens the video with the library's video source, runs the Detector and the
Recognizer step (without a thread) on every frame, applies the Action
Trigger's threshold rule, and prints one line per result: the time in the
video, the kind (`recognized`, `ignored` or `discarded`), the spell and its
confidence (or the discard reason). `--strictness` replaces the file's value
and `--json` prints one JSON object per line instead. It exits with status 1
and a message when the video, model or profile cannot be used.

**Acceptance criteria.**

- [x] `models` on a folder of synthetic classifiers prints each model and the
      reasons for the unusable ones, and works with no camera.
- [x] `replay` on a synthetic video with known gestures and a fake classifier
      prints the expected results in time order; `--strictness` changes the
      kinds; `--json` lines parse as JSON with camel case keys.
- [x] A video that does not exist, an unusable model and a missing profile each
      give status 1 and a message that says which.
- [x] Replay uses the same Detector and Recognizer step as the live path (one
      shared implementation, checked by review).

## 8. Web UI tasks

### INF-U1 Theme and shell

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A13
- **Requirements**: R7.1 to R7.5
- **Design**: ID 4.1

**Description.** The single-page application shell (Preact and htm, vendored,
no build step) that keeps the latest state snapshot from the event stream and
shows the page of the current stage, and the theme of `ID` 4.1: the palette as
style variables, the two vendored fonts (Cinzel and EB Garamond, with their
licenses and sources in `VERSIONS.md`), the set of SVG icons (wand, star,
scroll, key, hourglass, candle, owl, orb) as components, the scroll-like panel
and the gold-lined buttons, and the navigation path of six stars of `ID` 4.1,
with the sound mute switch. The pages of the stages are empty frames here, each
with the stage's title. JavaScript and CSS lines are wrapped at 80 columns by
hand.

**Acceptance criteria.**

- [x] The vendored libraries and fonts are present with a `VERSIONS.md` that
      lists each file's name, version, license and source.
- [x] The shell shows the page of the current stage; two browser windows show
      the same page and state.
- [x] The navigation marks the current stage, lights the reached stages and
      makes them clickable, and locks the others.
- [x] Every text and its background meet a contrast of 4.5 to 1 (checked with a
      script or a tool and noted in the task).
- [x] Each icon renders at 24 and 96 pixels; none is a logo or crest of a
      third party.
- [x] No JavaScript or CSS line exceeds 80 columns.

### INF-U2 Gate and Wand Shop pages

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U1
- **Requirements**: R1.1 to R1.4, R2.1, R7.2
- **Design**: ID 4.1

**Description.** The Gate page: the cameras with previews, the models (the mock
marked, unusable ones greyed with the reason), the saved profiles as returning
wizards, the warnings and the failure reason, and the button to begin, with the
defaults of the configuration preselected. The Wand Shop page: a shelf with a
wand for each entry of `wands.yaml` (a wand icon with a ball of the wand's
color, its name and description); choosing one lights it and enables Continue.
Texts speak in the story's voice.

**Acceptance criteria.**

- [x] The Gate lists cameras, models and profiles from the endpoints; an
      unusable model cannot be chosen and shows its reason; the mock is
      labelled as a mock.
- [x] Begin sends the choice, and a failed begin shows its reason at the Gate.
- [x] Choosing a profile and beginning goes to the Practice Hall.
- [x] The Wand Shop shows every wand; choosing one sends it, and Continue
      advances to the Attunement.

### INF-U3 Attunement page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U1, INF-A9
- **Requirements**: R3.1 to R3.5
- **Design**: ID 3.3, 4.1

**Description.** The Attunement page: the live view with the countdown of the
pose, then the frozen frame with the mask over it, a spark effect and the
`spark` sound at every click, the meter with its three parts named in the
story's words, the guidance text from the state, the live view again for the
Verify phase, the Pose again button, and Continue when the attunement is done.

**Acceptance criteria.**

- [x] The countdown shows, then the frozen frame; clicks are sent in view
      coordinates and the mask updates after each.
- [x] The three parts of the meter and the total follow the state; Continue is
      disabled until the meter is full.
- [x] The guidance text changes with the situation (other regions, wand lost).
- [x] Pose again returns to the countdown.
- [x] The page is checked once with a camera and the wand, and the result noted
      in the task.

### INF-U4 Training Ground page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U1, INF-A10
- **Requirements**: R4.1 to R4.6
- **Design**: ID 3.4, 4.1

**Description.** The Training Ground page: the live view with the orb drawn at
the position of each `motion` reading, glowing brighter while the state says
the tip is on it, a progress ring for the step, the instruction of the step,
the outcome of a step that could not finish with a button to repeat it, and,
at the end, the two readings (steadiness and swiftness) and a box to name and
save a profile, with Continue.

**Acceptance criteria.**

- [x] The orb follows the readings at the frame rate, rests during Still and
      moves during Follow; it glows when the tip is on it.
- [x] The ring follows the step's progress and the instruction follows the
      step.
- [x] A failed step shows its reason and a repeat button.
- [x] Saving a profile sends the name and shows the result, including the
      refusal of a bad name.
- [x] The page is checked once with a camera and the wand, and the result noted
      in the task.

### INF-U5 Practice Hall page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U1, INF-A11
- **Requirements**: R5.1 to R5.5
- **Design**: ID 4.1

**Description.** The Practice Hall page: the live view with the glowing trail
of the tip while it moves, which fades out over 1.5 seconds once the reading
says idle; the list of the spells with their sigils (from `GET /api/spells`);
the guide pattern of the chosen spell drawn on the view; the confidence of the
last attempt at the chosen spell; the strictness slider (lenient to strict)
with the threshold it gives; and the buttons Keep practicing and Go to the
Spell Chamber. Sigils are drawn from the pattern points in the spell's color
inside a round medallion; the same sigil component is used by the Spell Chamber.

**Acceptance criteria.**

- [x] The trail follows the tip in view coordinates, mirrored as the view is,
      and fades after the wand stops, whatever its length.
- [x] Choosing a spell shows its guide; choosing it again clears it.
- [x] After an attempt at the chosen spell, the confidence and the favored
      spell are shown, and no effect or sound is played.
- [x] The slider changes the strictness through the endpoint and shows the
      threshold in force.
- [x] Go to the Spell Chamber advances; Keep practicing leaves things as they
      are.

### INF-U6 Spell Chamber page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U1, INF-A7
- **Requirements**: R6.2 to R6.8, R6.10
- **Design**: ID 4.1

**Description.** The Spell Chamber page: the live view with the effect layer
over it, and over the view the latest spell as a sigil with its name and the
confidence as a percentage. The sigil's size, glow and color follow the
confidence position of the result as `ID` 4.1 states (size 0.8 plus 0.6 of the
position, glow 0.3 plus 0.7 of it, color from copper to bright gold). The page
also shows the history of recent spells (small sigils with name and
percentage), the strictness slider, Pause or Resume, a muted line with the
frame rate, the classification time and the number of ignored gestures, and the
keys P and M. An ignored gesture or a discarded motion changes nothing on the
page except the count.

**Acceptance criteria.**

- [x] A recognized result shows the sigil, name and percentage; two results of
      different confidence differ visibly in size and brightness, and the
      sizes and glows equal the formulas (checked on the computed styles).
- [x] An ignored gesture and a discard show no spell, no effect and no sound,
      and only the count increases.
- [x] The history shows the recognized spells, newest first, up to the
      configured size.
- [x] The slider changes the strictness, applying to the next gesture.
- [x] Pause and Resume, and the key P, change the run and the button's label
      follows the state; M switches the view to the mask and back.

### INF-U7 Effects and sounds

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U6
- **Requirements**: R6.3, R3.2
- **Design**: ID 4.1

**Description.** The effect layer and the sound presets of `ID` 4.1. On each
`action` event the page draws the event's effect (`sparkle`, `flash`, `ripple`
or `none`) in its color with its text for about two seconds, and plays its
sound preset, synthesized with the Web Audio interface (no sound files):
`chime`, `shimmer`, `whoosh`, `bell` and the `spark` tick of the Attunement.
Effects of events in quick succession may overlap. The mute switch silences
everything. If the browser refuses to play, a notice with a button to enable
sound appears. The Preview row of the Spell Chamber (one button for each
spell) sends the preview request so each action can be tried without a
gesture.

**Acceptance criteria.**

- [x] Each of the three effects draws and ends by itself after about two
      seconds; `none` draws nothing; the text is shown with every effect except
      `none`.
- [x] Each sound preset plays and ends by itself within three seconds; an event
      with no sound plays none; mute silences all.
- [x] A refused playback shows the notice, and the button then allows sound.
- [x] The effect layer does not block clicks on the page.
- [x] Every spell's preview is tried once by eye and ear, and the impression
      noted in the task for the later choice of final effects and sounds.

## 8.1 Revision: the Attunement game

These tasks replace the first Attunement (INF-A9, INF-U3) with the game of
`ID` 3.3: a frosted view to pick the ball's tiles in, and clicks that
include or exclude.
They come from the first run with a person (the five clicks were found
redundant with the clean-ball check, and the wizard could not remove another
region of the same color).

### INF-L1 Patches and excluding clicks in the color calibrator

- **Type**: feat
- **Status**: Completed
- **Depends on**: none
- **Requirements**: R3.3, R3.4, R3.7
- **Design**: Lib 7

**Description.** In `wand-core`, extend the color calibrator with patches
(rectangles sampled from all their usable pixels) and excluding clicks as
`Lib` 7 describes, in the library only (no web code). Clicks of both
kinds are kept and the settings are derived from all of them every time. The
result reports the marked regions with their positions, and the excluding
clicks that could not be separated.

**Acceptance criteria.**

- [x] A patch over a shaded synthetic ball (highlight, body and shadow in one
      patch, or in three) gives ranges that mark the whole ball; a patch of the
      background adds nothing and is reported.
- [x] On a synthetic frame with two discs of clearly different hue, a click on
      each and an excluding click on the second leaves the first marked alone.
- [x] Two discs of the same color: the excluding click is reported as not
      separable and the settings do not change.
- [x] The settings equal those from the same clicks in another order.
- [x] Clicking the ball again after an exclusion never marks the excluded
      region again, or reports it as not separable.
- [x] The existing calibrator tests pass unchanged, and the library's design
      version is approved with the change.

### INF-A15 Attunement game

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A9, INF-A11, INF-L1
- **Requirements**: R3.2 to R3.7
- **Design**: ID 3.3, 4.5, 5.2

**Description.** Rework the Attunement of INF-A9 as `ID` 3.3 says, with no web
code: the phases Pose, Find, Tune, Verify and Done; picks of tiles (patches in
view coordinates, flipped to camera coordinates when the view is mirrored,
kept as places in the picture so that the tile size can change); the hints (the
tiles of a given size whose average color is near the wand's); no limit on
picks or clicks; clicks that include or exclude; the meter of Found, Alone and
Steady with their shares; the mask returned with the ball's region and the
other regions apart (green and red); guidance texts for tiles with nothing to
follow, regions marked, a region that cannot be separated, and a lost wand.

**Acceptance criteria.**

- [x] Picking tiles over a shaded synthetic ball enters Tune, fills Found and
      marks the whole ball; picking background tiles does not, and says why.
- [x] More than five picks and clicks are accepted, and the meter never
      depends on how many there were.
- [x] The hints for a tile size are the tiles near the wand's color, and
      change with the size.
- [x] With a second disc of the same hue as the ball, an excluding click on it
      narrows the settings and fills Alone, then Verify and Done follow as
      before.
- [x] A region that cannot be separated leaves the settings unchanged and sets
      the guidance for it.
- [x] The mask picture has the ball in green and the others in red.

### INF-U8 Attunement game page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U3, INF-U7, INF-A15
- **Requirements**: R3.1 to R3.6, R7.2
- **Design**: ID 3.3, 4.1

**Description.** Rework the Attunement page of INF-U3: the still picture shown
through frosted glass (tiles of averaged color drawn in the browser from the
picture the server holds), the Frost slider, tapping and dragging over the
tiles to pick them (a gold spark and the `spark` sound), the gentle hint, then
the still picture with the green and red regions, clicks on the ball or on a
red region (a gold or a red spark), the meter of Found, Alone and Bond, the
guidance text, Pose again and Continue.

**Acceptance criteria.**

- [x] The tiles show the still picture's colors in their places, and the
      slider changes their size while keeping the picks.
- [x] A tap and a drag both pick tiles; the picks show on the tiles.
- [x] The hint lights tiles near the wand's color and never hides a tile.
- [x] After picks, the unfrosted still picture shows the ball in green and the
      other regions in red.
- [x] A click on a red region is sent as excluding, and the regions update.
- [x] The page is checked once with a camera and the wand, and the result noted
      in the task.

### INF-A16 Attunement of five picks and five clicks

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A15
- **Requirements**: R3.3 to R3.8
- **Design**: ID 3.3

**Description.** Change the Attunement of INF-A15 as `ID` 3.3 now says: remove
the Verify phase and the Steady part; Found is the counted tiles over five and
the Attunement goes to Tune by itself at five; Alone is the clicks over five
(at most 0.8 while another region is marked) and the Attunement is Done when
it is 1; the meter has the two parts Found and Alone at 50% each; going back
to Find from Tune keeps the picks. Tiles with no usable color do not count.

**Acceptance criteria.**

- [x] One or four counted tiles leave the phase at Find, and Found at 20% and
      80%; the fifth goes to Tune on its own.
- [x] A background tile does not count and says why.
- [x] With another region marked, any number of clicks leaves Alone at most
      0.8; excluding the region and reaching five clicks makes it Done.
- [x] With no region marked, five clicks on the ball make it Done.
- [x] The state has no Verify phase and no Steady part, and the journey test
      is updated.

### INF-A17 Training with a guide line and the Bond

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A10
- **Requirements**: R4.2, R4.2a
- **Design**: ID 3.4

**Description.** Change the Training Ground of INF-A10 as `ID` 3.4 now says:
the orb moves side to side along a horizontal line and then up and down along
a vertical one (7 seconds each, speed rising from 0.2 to 0.8 frame-heights
per second across the 14 seconds), the guide line's end points are in the
training reading, and a Bond step after the follow measures the tip found in
90% of frames for two seconds in a row, with a lapse restarting it.

**Acceptance criteria.**

- [x] The orb's positions stay on the horizontal line in the first half and on
      the vertical line in the second, and its speed rises as stated.
- [x] The reading carries the line's end points for each leg.
- [x] A follow that succeeds goes to the Bond; the Bond is full after two
      seconds of detection and restarts after a lapse; it changes no settings.
- [x] The motion settings from the two measurements are still derived, and the
      result stays correct for a fake wand moving along the lines.

### INF-U9 Attunement page: found and alone

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U8, INF-A16
- **Requirements**: R3.2 to R3.7
- **Design**: ID 3.3, 4.1

**Description.** Change the Attunement page as `ID` 3.3 now says: Find shows no
count and a Found percentage, and the page goes to the mask on its own; the
mask shows an Alone percentage and the clicks; a "Pick more tiles" link; the
meter of two parts; no live Verify view.

**Acceptance criteria.**

- [x] Picking fewer than five tiles stays on the frosted view and moves the
      Found percentage.
- [x] The fifth tile shows the mask without any button press.
- [x] Clicks on the mask move the Alone percentage and the page shows
      Continue when it is full.
- [x] The page is checked once with a camera and the wand.

### INF-U10 Training page: guide line and Bond

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U4, INF-A17
- **Requirements**: R4.2, R4.2a, R4.3
- **Design**: ID 3.4, 4.1

**Description.** Change the Training Ground page: the guide line drawn under
the orb, a message to follow the orb along the line, and the Bond step with
its percentage.

**Acceptance criteria.**

- [x] The line is drawn from the reading's end points and changes between the
      side-to-side leg and the up-and-down leg.
- [x] The message is shown during the follow.
- [x] The Bond step shows its percentage and the Continue button follows it.
- [x] The page is checked once with a camera and the wand.

### INF-A18 Bonding

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A17
- **Requirements**: R4.1 to R4.6
- **Design**: ID 3.4

**Description.** Replace the Training Ground of INF-A10 and INF-A17 with the
Bonding of `ID` 3.4, as in the data collection application: hold still for
three seconds, then move the wand in any pattern for five, the first half
second of each dropped, and give the two sets of detections to the library's
motion calibrator. No orb, guide line or Bond step. The steps are Still and
Wave; a failed Wave can be repeated, and training again after it is done
starts from the Still.

**Acceptance criteria.**

- [ ] Detections held still and then moved in any pattern complete the
      bonding, and the motion settings are the calibrator's on the same
      detections.
- [ ] Holding still through the Wave gives the repeat message and the Wave
      can be repeated on its own.
- [ ] No tip for two seconds stops the step with the "cannot see" message.
- [ ] The state has no orb, line or Bond step, and the journey test is
      updated.

### INF-U11 Bonding page

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-U10, INF-A18
- **Requirements**: R4.3, R4.5, R4.6
- **Design**: ID 3.4, 4.1

**Description.** Rename the stage and its page to the Bonding, remove the orb
layer, and show the live view, the progress ring, the instruction for each
step and, at the end, the two readings and the box to save a profile.

**Acceptance criteria.**

- [ ] The page and the stage's star are named Bonding.
- [ ] The instruction changes from keeping still to moving the wand any way.
- [ ] The page is checked once with a camera and the wand.

### INF-A19 Wand registry and name suggestions

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A11
- **Requirements**: R2.6
- **Design**: ID 3.1a, 5.4

**Description.** Registering wands: the five colors with their starting vision
settings (pink, blue, orange, yellow, green), the random name suggestion (a
color word and a wood), unique ids and names across `wands.yaml` and
`wands.local.yaml`, writing the registered wand to `wands.local.yaml`, reading
that file after `wands.yaml`, and `POST /api/wands` and `GET
/api/wands/suggestion`. A name already used is refused with a reason.

**Acceptance criteria.**

- [x] The suggestion for each color is a word of that color and a wood, and a
      seeded generator gives repeatable suggestions.
- [x] A registered wand is on the list at once, is kept in
      `wands.local.yaml` and is there after a restart; `wands.yaml` is never
      written.
- [x] A name used already (any case) is refused; an unknown color is refused.
- [x] Each color's starting settings find a ball of that color in a synthetic
      frame.

### INF-A20 Wand calibration and the route

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A19, INF-A12
- **Requirements**: R2.3 to R2.5
- **Design**: ID 3.1a, 5.2

**Description.** Choosing a wand loads its saved profile when
`profiles/<id>.yaml` exists; the wand list says which wands have one;
`POST /api/journey/route` (`use`, `color`, `motion`, `both`; `use` only for a
wand with a calibration) sets the route; `advance` follows the route and
leaves out the stages not on it; `PUT /api/wand/settings` keeps the vision and
motion settings in force as the wand's profile.

**Acceptance criteria.**

- [x] A wand with a saved profile loads its vision and motion settings;
      one without gets its color's settings and the default motion.
- [x] Each route visits the stages it should and no others, and the Practice
      Hall is reachable after it; `use` is refused for a wand with no profile.
- [x] Keeping writes the settings in force and no others, and overwrites.
- [x] Choosing another wand discards the route and the tuning.

### INF-U12 Wand Shop: routing, keeping and registering

- **Type**: feat
- **Status**: Completed
- **Depends on**: INF-A19, INF-A20, INF-U11
- **Requirements**: R2.1 to R2.6
- **Design**: ID 3.1a, 4.1

**Description.** The Wand Shop page shows a mark on wands with a saved
calibration, the four ways on after choosing, the registration (color swatches,
the name box with its suggestion and a button for another); the Attunement,
Bonding and Practice pages get the button to keep the settings for the wand.

**Acceptance criteria.**

- [x] The four ways on are shown after choosing a wand (only tuning both for a
      wand with no calibration), and each leads where the design says.
- [x] Registering shows the new wand on the shelf at once; a refused name shows
      the reason.
- [x] The keep button saves and says so.
- [x] The page is checked once with a camera and the wand.

## 9. Verification tasks

### INF-V1 End-to-end test

- **Type**: test
- **Status**: Completed
- **Depends on**: INF-A13, INF-A14
- **Requirements**: N5, N6, N7
- **Design**: ID 7

**Description.** An automated test of the whole journey without a camera or a
browser: a fake frame source of synthetic frames (a disc that is held up,
clicked on, held still, followed and drawn through the spell patterns), the
mock model, a temporary config folder, and the application started with the
test client. It goes through the Gate, the Wand Shop, the Attunement, the
Training Ground and the Practice Hall into the Spell Chamber, receives the
events, and checks the results and actions; it also runs `replay` on the
same gestures written to a video, and loads a saved real classifier.

**Acceptance criteria.**

- [x] The journey completes with the state at each stage as `ID` 3.1 says and
      the vision and motion settings changed by their stages.
- [x] In the Spell Chamber, a gesture equal to a pattern gives a recognized
      result and an `action` event for that spell; a random motion gives
      neither and increments the ignored count; a motion that is too short
      gives a discard and no event.
- [x] `replay` of the same gestures prints the same kinds and spells.
- [x] A saved real classifier loads and predicts in the test with `wand-train`
      and any neural network library made unimportable.
- [x] After the journey, the only file created is the profile the test chose
      to save (N7).

### INF-V2 Walkthrough with the mock model

- **Type**: test
- **Status**: In progress
- **Depends on**: INF-U2 to INF-U7, INF-V1
- **Requirements**: R1 to R7, N3, N4
- **Design**: ID 3, 4

**Description.** Write `inference/docs/manual-tests.md`, a checklist in the
manner of `data-collection/docs/manual-tests.md`, and run it by hand with a
real camera and a real wand and the mock model: each stage of the journey, the
orb, the trail, the strictness at both ends, the confidence cue, the effects
and sounds, going back and forward, returning with a saved profile, pause and
resume, an unplugged camera, and a browser window resized. Record what was
found, including impressions of the theme, the effects and the sounds, so that
the final choices can be made (`ID` 9).

**Acceptance criteria.**

- [ ] The checklist covers every item above.
- [ ] The whole journey is completed by someone who has not seen the
      application, without help, and where they hesitated is noted.
- [ ] The frame rate stays within a few frames of the camera's rate while the
      orb and the trail are drawn (N3), measured and noted.
- [ ] The run is done on macOS; Linux is done or its absence is noted (N4).
- [ ] Defects found are fixed or recorded as tasks.

### INF-V3 Real model

- **Type**: test
- **Status**: In progress
- **Depends on**: INF-V2, TR-V2 (a trained model in `models/`)
- **Requirements**: R6, N2
- **Design**: ID 4, 7, 9

**Description.** Run the checklist again with the first trained model chosen
at the Gate instead of the mock. Choose the threshold range and the default
strictness from the model's training report (`training/docs/design.md`,
section 9.3), the final effects, colors and sounds from the notes of INF-V2,
and update `config/actions.yaml`, the To Do of `ID` 9 and `docs/notes.md`
accordingly.

**Acceptance criteria.**

- [ ] The trained model is listed and usable at the Gate and replaces the mock
      with no other change.
- [ ] Each of the model's spells is recognized when drawn, and a few backward
      or random motions are ignored, at the chosen default strictness; the
      rates are noted.
- [ ] The action starts within 100 ms of the gesture being reported (N2),
      measured and noted.
- [ ] `config/actions.yaml` holds the chosen range, strictness, effects,
      colors and sounds.

**Progress.** Model `mlp-20261213-102720` (training report
`reports/mlp/training/mlp-20261213-102720/`) is listed and usable, and is the
default model in `config/inference.yaml`. The threshold range is now 0.50 to
0.99. On the test set the model recognizes 98.5% of spells at threshold 0.9,
but 54% of backward motions still pass; at 0.99 the figures are 93.6% and
25.6%. Still to do: the walkthrough with a person, the strictness, effects,
colors and sounds, and the latency measure.
