# Classifier Family: Logistic Regression - Design

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document describes the logistic regression family of classifiers
(logreg) and the trainer that trains it. After reading it you will know the
model, its hyperparameters and defaults, how it is trained, what it saves,
how inference runs it without a machine learning library, the experiment
definitions that explore it, and how it is tested. The framework it plugs
into is in `training/docs/design.md` (sections 6 to 8); the form of a saved
classifier is in `lib/docs/design.md`, section 13.

The family meets the four constraints that the framework sets for every
family:

- It reads the fixed 190-number normalized gesture and outputs a probability
  for every label.
- Everything it learns from data, including the feature scaling, comes from
  the training set it is given (no leakage).
- It trains on a laptop in a time that allows an exploration of many
  hyperparameter candidates, with about 7,000 gestures and 7 labels.
- Inference must not need the training library.

Logistic regression is the simplest family: one linear score per label,
turned into probabilities by a softmax. It is the baseline against which the
other families are judged. A standard solver (scikit-learn), which only the
training tool installs, fits it; the saved model is two plain arrays and the
scaling, which the shared library evaluates with numpy alone.

## 2. Components

- **Logistic regression trainer**: The trainer of the family. It is a
  subclass of the common trainer (`training/docs/design.md`, section 6) and
  adds the scaling, the fit and the family's own metrics.
- **Logistic regression classifier** (shared library): Loads a saved model
  and predicts with numpy, and registers itself as the loader of the family
  `logreg`.
- **Experiment definitions**: Files in `experiments/logreg/` that explore the
  hyperparameters of section 3.3.

The trainer fits and saves; the classifier loads and predicts. They share
only the saved form (section 7).

## 3. The model

### 3.1 Input

The input is the normalized gesture: 63 steps of (dx, dy, magnitude), then
the duration, 190 numbers (`docs/architecture.md`, section 4.3), seen as one
flat vector.

**Feature scaling.** The inputs differ in scale (displacements are fractions
of a frame-height, the duration is seconds), and the penalty of section 3.2
treats every weight alike, so the inputs are put on one scale first. The
trainer standardizes every input to zero mean and unit standard deviation,
using the training set it is given. An input with a standard deviation of
zero is given a deviation of 1. The means and deviations are saved with the
model and applied at inference.

### 3.2 Linear scores and softmax

```text
 190 inputs --> scale --> weights (190 by L) + biases (L)
                                   |
                          one score per label
                                   |
                                softmax
                                   |
                       one probability per label
```

- Each label has a weight for every input and a bias. Its score is the
  weighted sum of the scaled inputs plus the bias.
- The softmax turns the scores into probabilities that sum to 1; the
  confidence is the largest probability, as for every family.
- The weights are fitted by minimizing the log loss on the training set plus
  an L2 penalty on the weights. `c` is the inverse of the penalty's strength:
  a small `c` keeps the weights small and the probabilities soft, a large `c`
  lets the model fit the training set more tightly.

The model is linear in the 190 numbers. It can still separate the spells
well, because the steps keep the direction of the motion at each moment of
the gesture, and the spells differ in those directions.

### 3.3 Hyperparameters

| Name | Kind | Default | Range or choices | Meaning |
|---|---|---|---|---|
| `c` | float | 1.0 | 0.0001 to 1000 | Inverse penalty strength |
| `tolerance` | float | 0.0001 | 0.0000001 to 0.01 | Solver stopping tolerance |
| `maxIterations` | int | 1000 | 50 to 100000 | Solver iteration limit |

- `c` is the hyperparameter that matters. Its default of 1 was best in a
  first measurement on one fold of the real training data (section 5).
- `tolerance` and `maxIterations` bound the solver. A fit that reaches the
  limit is reported by a metric (section 4), so a candidate that does not
  converge cannot stall an exploration unnoticed.

The trainer validates the values as the framework requires and rejects an
unknown name, a wrong kind or a value out of range with an error that names
the hyperparameter.

## 4. Training

The trainer is given a training set and an evaluation set and knows nothing
about folds.

1. **Scale.** It computes the means and deviations from the training set and
   scales the training set with them.
2. **Fit.** It fits the multinomial logistic regression on the scaled
   training set with the L2 penalty of `c`.
3. **Evaluate.** It gives the probabilities for the evaluation set through
   the same classifier that inference uses, and the framework computes the
   metrics.

The solver makes no random choices, so the same data and hyperparameters
give the same model on the same machine; the seed is not used.

**Metrics.** The trainer reports the standard metrics and these of its own:

| Metric | Meaning |
|---|---|
| `macro_precision` | Precision averaged over labels |
| `macro_recall` | Recall averaged over labels |
| `iterations_run` | Iterations the solver ran |
| `iteration_limit_hits` | 1 if the fit stopped at `maxIterations` |

`macro_precision` and `macro_recall` are computed as for the SVM family
(`training/docs/family-svm.md`, section 4). `time_per_gesture_ms` is measured
through the same numpy classifier that inference uses.

## 5. Cost of an exploration

In a measurement on one training fold of the real data (5,680 gestures,
7 labels, a laptop CPU), one fit took under 0.1 seconds and 20 to 60
iterations for `c` from 0.001 to 100. An exploration of 8 candidates by
5 folds therefore takes seconds, well within N4.

## 6. Experiment definitions

A definition is a file in `experiments/logreg/` in the format of
`training/docs/design.md`, section 7. Two are provided:

- `logreg-coarse`: a wide search over the penalty, `c` a log range from
  0.0001 to 1000 with a count of 8 (one value per power of ten), 8
  candidates.
- `logreg-fine`: a narrow search around the best candidate of a coarse run,
  `c` a log range from 0.1 to 10 with a count of 7, 7 candidates. It is
  provided around the default and is edited by hand after reading the coarse
  report.

Both use 5-fold cross-validation and rank by `log_loss`, as the other
families do: log loss scores the probabilities, which the confidence
threshold relies on. Metric names are snake case, as in the results files.

## 7. Saved model

The trainer saves into the classifier folder (`models/logreg/<model id>/`),
in the form of `lib/docs/design.md`, section 13:

- `classifier.json`: the common fields, with the family `logreg`, and the
  hyperparameter values.
- `model.npz`: a single file of arrays, with no code and no pickled objects.
  With L labels:

| Array | Shape | Content |
|---|---|---|
| `means`, `deviations` | 190 | Scaling values |
| `weights` | 190 by L | One column of weights per label |
| `biases` | L | One bias per label |

The labels are in the order of `classifier.json`. With two labels the solver
fits one score; it is saved as two columns, the first all zeros with a bias
of zero, which gives the same probabilities.

**Inference.** The classifier in the shared library scales the gesture,
multiplies by the weights, adds the biases and applies a softmax that
subtracts the largest score first. It needs numpy only, and batch and single
predictions agree. The trainer predicts with this same classifier, built from
its arrays in memory. The model is about 15 KB.

## 8. Decisions

| Decision | Reason |
|---|---|
| scikit-learn for training | Standard, reliable solver |
| Arrays, not the solver's object | Inference needs no solver library (N6) |
| Standardize inputs | The penalty treats every weight alike |
| Multinomial, not one-versus-rest | One fit; probabilities sum to 1 |
| L2 penalty only | Smooth, fast; a first measurement was good |
| No calibration layer | The fit itself minimizes the log loss |
| Rank by log loss | The confidence threshold needs good probabilities |

## 9. Testing

- **Hyperparameters**: each unknown name, wrong kind and out-of-range value
  is rejected with its name; missing ones take the defaults of section 3.3.
- **Scaling**: the means and deviations come from the training set given,
  not from the evaluation set; a constant input is left unscaled.
- **Learning**: on a small synthetic set of distinct shapes, the model
  reaches high accuracy.
- **Reproducibility**: two runs give identical arrays.
- **Saved form**: the saved file holds only arrays and loads without pickle.
  The library classifier, loaded with no solver library installed, gives
  probabilities equal to the solver's to within 1e-6, for two labels and for
  more, and to values computed by hand for a small model.
- **Metrics**: the family's metrics are reported; `iteration_limit_hits` is 1
  when the limit is reached.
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
| R3.6 | 3.1, 4 |
| R3.7 | 2, 6 |
| R4 | 6 |
| N1 | 4 |
| N2 | 3.1, 4 |
| N4 | 5 |
| N6 | 7 |
