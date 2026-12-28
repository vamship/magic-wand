# Classifier Family: Random Forest - Design

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document describes the random forest family of classifiers (forest)
and the trainer that trains it. After reading it you will know the model,
its hyperparameters and defaults, how it is trained, what it saves, how
inference runs it without a machine learning library, the experiment
definitions that explore it, and how it is tested. The framework it plugs
into is in `training/docs/design.md` (sections 6 to 8); the form of a saved
classifier is in `lib/docs/design.md`, section 13.

The family meets the four constraints that the framework sets for every
family:

- It reads the fixed 190-number normalized gesture and outputs a probability
  for every label.
- Everything it learns from data comes from the training set it is given (no
  leakage).
- It trains on a laptop in a time that allows an exploration of many
  hyperparameter candidates, with about 7,000 gestures and 7 labels.
- Inference must not need the training library.

A random forest is many decision trees, each grown on a random resample of
the training set and choosing each split among a random subset of the
inputs. Its probability for a label is the share of that label in the leaves
the gesture reaches, averaged over the trees. A standard solver
(scikit-learn), which only the training tool installs, grows the trees; the
saved model is the trees' nodes as plain arrays, which the shared library
walks with numpy alone.

## 2. Components

- **Random forest trainer**: The trainer of the family. It is a subclass of
  the common trainer (`training/docs/design.md`, section 6) and adds the
  growing of the trees and the family's own metrics.
- **Random forest classifier** (shared library): Loads a saved forest and
  predicts with numpy, and registers itself as the loader of the family
  `forest`.
- **Experiment definitions**: Files in `experiments/forest/` that explore
  the hyperparameters of section 3.3.

The trainer fits and saves; the classifier loads and predicts. They share
only the saved form (section 7).

## 3. The model

### 3.1 Input

The input is the normalized gesture: 63 steps of (dx, dy, magnitude), then
the duration, 190 numbers (`docs/architecture.md`, section 4.3), seen as one
flat vector. A tree compares one input with a threshold at each split, so the
scale of an input does not matter and the inputs are not scaled.

### 3.2 Trees

```text
 190 inputs --> tree 1: input 37 <= 0.012 ? left : right ... --> leaf shares
            --> tree 2: ...                                  --> leaf shares
            --> ...
                                   |
                     mean of the leaf shares over the trees
                                   |
                       one probability per label
```

- Each internal node of a tree compares one input with a threshold: a
  gesture whose value is at most the threshold goes to the left child,
  otherwise to the right child. A leaf holds the share of each label among
  the training gestures that reached it.
- Each tree is grown on a **bootstrap** sample of the training set (as many
  gestures as the set, drawn with replacement), and at each split chooses the
  best of a random subset of the inputs (`featureFraction` of the 190). The
  randomness makes the trees differ, so their average is steadier than any
  one tree.
- A split is chosen to make the children purer, by the Gini impurity or the
  entropy (`criterion`). A tree grows until its leaves are pure, until a
  leaf would hold fewer than `minSamplesLeaf` gestures, or until it reaches
  `maxDepth`.
- The probabilities are the mean, over the trees, of the label shares of the
  leaf each tree gives. They sum to 1, and the confidence is the largest, as
  for every family.

### 3.3 Hyperparameters

| Name | Kind | Default | Range or choices | Meaning |
|---|---|---|---|---|
| `treeCount` | int | 300 | 10 to 2000 | Number of trees |
| `maxDepth` | int | 0 | 0 to 100 | Depth limit; 0 is no limit |
| `minSamplesLeaf` | int | 1 | 1 to 50 | Fewest gestures in a leaf |
| `featureFraction` | float | 0.07 | 0.005 to 1.0 | Share of inputs per split |
| `criterion` | choice | `gini` | `gini`, `entropy` | Split quality |
| `bootstrap` | bool | true | true, false | Grow on a resample |

- `featureFraction` of 0.07 tries 13 of the 190 inputs at each split, close
  to the usual square root of the number of inputs. At least one input is
  always tried.
- More trees give steadier probabilities at a cost in time and size; the
  default of 300 was steady in a first measurement (section 5).
- `minSamplesLeaf` and `maxDepth` limit how finely a tree fits the training
  set. Larger leaves give softer probabilities.
- Without `bootstrap` every tree sees the whole training set and differs only
  by the inputs tried at each split.

The trainer validates the values as the framework requires and rejects an
unknown name, a wrong kind or a value out of range with an error that names
the hyperparameter.

## 4. Training

The trainer is given a training set and an evaluation set and knows nothing
about folds.

1. **Grow.** It grows the trees on the training set with the
   hyperparameters. The bootstrap samples and the inputs tried at each split
   are drawn with the seed of the run, so the same data, hyperparameters and
   seed give the same forest. The trees are grown in parallel on all
   processor cores; the result does not depend on the number of cores.
2. **Store.** It copies the nodes of every tree into the arrays of section 7.
3. **Evaluate.** It gives the probabilities for the evaluation set through
   the same classifier that inference uses, and the framework computes the
   metrics.

**Metrics.** The trainer reports the standard metrics and these of its own:

| Metric | Meaning |
|---|---|
| `macro_precision` | Precision averaged over labels |
| `macro_recall` | Recall averaged over labels |
| `node_count` | Nodes of all trees together |
| `mean_depth` | Depth of the trees, averaged |

`macro_precision` and `macro_recall` are computed as for the SVM family
(`training/docs/family-svm.md`, section 4). `time_per_gesture_ms` is measured
through the same numpy classifier that inference uses.

## 5. Cost of an exploration

In a measurement on one training fold of the real data (5,680 gestures,
7 labels, a laptop CPU with all cores), a forest of 300 trees grew in 0.6
seconds with the defaults and in 2 seconds when a third of the inputs is
tried at each split; the trees were 14 levels deep, with about 55,000 nodes
in all. An exploration of 36 candidates by 5 folds therefore takes a few
minutes, as N4 requires.

## 6. Experiment definitions

A definition is a file in `experiments/forest/` in the format of
`training/docs/design.md`, section 7. Two are provided:

- `forest-coarse`: a wide search, `treeCount` 100 and 300, `minSamplesLeaf`
  1, 3 and 10, `featureFraction` a log range from 0.02 to 0.3 with a count of
  3, and `criterion` `gini` and `entropy`: 36 candidates.
- `forest-fine`: a narrow search around the best candidate of a coarse run.
  It is provided around the defaults (`treeCount` 300, 600 and 1000,
  `minSamplesLeaf` 1, `featureFraction` a log range from 0.04 to 0.12 with a
  count of 3, `criterion` `gini`: 9 candidates) and is edited by hand after
  reading the coarse report.

Both use 5-fold cross-validation and rank by `log_loss`, as the other
families do. Metric names are snake case, as in the results files.

## 7. Saved model

The trainer saves into the classifier folder (`models/forest/<model id>/`),
in the form of `lib/docs/design.md`, section 13:

- `classifier.json`: the common fields, with the family `forest`, and the
  hyperparameter values.
- `model.npz`: a single file of arrays, with no code and no pickled objects.
  The nodes of all trees are stored one after the other, tree by tree. With
  T trees, M nodes in all, L labels and 190 inputs:

| Array | Shape | Content |
|---|---|---|
| `roots` | T | Node number of each tree's root |
| `features` | M | Input compared at the node; -1 for a leaf |
| `thresholds` | M | Threshold of the node |
| `leftChildren` | M | Node number of the left child; -1 for a leaf |
| `rightChildren` | M | Node number of the right child; -1 for a leaf |
| `shares` | M by L | Label shares at the node; each row sums to 1 |

The labels are in the order of `classifier.json`. Node numbers count over
all trees. A node's children come after it and within its own tree, so a
walk from a root always ends at a leaf.

**Inference.** The classifier in the shared library starts every gesture at
the root of every tree, and moves all of them one level down at a time until
each has reached a leaf, then averages the leaves' shares over the trees.
The gesture's values are compared in single precision, as the solver does,
so the classifier follows the same paths. It needs numpy only, and batch and
single predictions agree. The trainer predicts with this same classifier,
built from its arrays in memory. A forest of 300 trees of about 180 nodes
each is about 4 MB, most of it the label shares.

## 8. Decisions

| Decision | Reason |
|---|---|
| scikit-learn for training | Standard, reliable, fast tree growing |
| Arrays, not the solver's object | Inference needs no solver library (N6) |
| No scaling | Trees compare one input with a threshold |
| Shares at every node | One array, simple to check; leaves use them |
| Walk all trees a level at a time | A few numpy steps, not a loop per tree |
| Single-precision comparison | Follows the solver's paths exactly |
| Fraction of inputs, not a rule | A number can be explored in a range |
| No calibration layer | Averaged shares are already soft |
| Rank by log loss | The confidence threshold needs good probabilities |

## 9. Testing

- **Hyperparameters**: each unknown name, wrong kind and out-of-range value
  is rejected with its name; missing ones take the defaults of section 3.3.
- **Learning**: on a small synthetic set of distinct shapes, the forest
  reaches high accuracy.
- **Reproducibility**: two runs with the same seed give identical arrays,
  and different seeds give different forests.
- **Saved form**: the saved file holds only arrays and loads without pickle.
  The library classifier, loaded with no solver library installed, gives
  probabilities equal to the solver's to within 1e-9, for two labels and for
  more, and to values computed by hand for a small forest set by hand.
  Arrays that do not form trees (a child before its parent or outside its
  tree, an input out of range, shares that do not sum to 1) are rejected.
- **Metrics**: the family's metrics are reported; `node_count` equals the
  number of saved nodes.
- **Definitions**: both definitions pass the framework's checks and
  enumerate the expected number of candidates.
- **Exploration**: a short exploration on the synthetic set runs through the
  explorer and the final training.
- Real data is not used in tests.

## 10. Requirement coverage

| Requirement | Design |
|---|---|
| R3.1, R3.4 | 3.3, 4 |
| R3.2 | 4 |
| R3.6 | 4 |
| R3.7 | 2, 6 |
| R4 | 6 |
| N1 | 4 |
| N2 | 4 |
| N4 | 5 |
| N6 | 7 |
