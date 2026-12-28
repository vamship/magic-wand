# Classifier Family: SVM - Design

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## 1. Overview

This document describes the support vector machine family of classifiers
(SVM) and the trainer that trains it. After reading it you will know the
model, how it turns margins into probabilities, its hyperparameters and
defaults, how it is trained, what it saves, how inference runs it without a
machine learning library, the experiment definitions that explore it, and how
it is tested. The framework it plugs into is in `training/docs/design.md`
(sections 6 to 8); the form of a saved classifier is in `lib/docs/design.md`,
section 13.

The family has to meet four constraints that the framework sets:

- It reads the fixed 190-number normalized gesture and outputs a probability
  for every label, like every family.
- Everything it learns from data, including the feature scaling and the
  mapping from margins to probabilities, comes from the training set it is
  given (no leakage).
- It trains on a laptop in a time that allows an exploration of many
  hyperparameter candidates, with about 7,000 gestures and 7 labels.
- Inference must not need the training library.

An SVM separates two labels by the boundary with the widest margin, and gives
a signed score (the decision value) rather than a probability. The design
meets the constraints with a kernel SVM trained one pair of labels at a time
by a standard solver (scikit-learn) that only the training tool installs, a
calibration layer that turns the decision values into probabilities and is
fitted on cross-validated decision values of the training set, and a saved
model that is plain arrays, which the shared library evaluates with numpy
alone.

## 2. Components

- **SVM trainer**: The trainer of the family. It is a subclass of the common
  trainer (`training/docs/design.md`, section 6) and adds the scaling, the
  pairwise SVMs, the calibration and the family's own metrics.
- **SVM classifier** (shared library): Loads a saved SVM and predicts. It
  computes the kernel, the decision values and the calibration with numpy,
  and registers itself as the loader of the family `svm`.
- **Experiment definitions**: Files in `experiments/svm/` that explore the
  hyperparameters of section 3.4.

The trainer fits and saves; the classifier loads and predicts. They share only
the saved form (section 7), so the library has no dependency on the training
library.

## 3. The model

### 3.1 Input

The input is the normalized gesture: 63 steps of (dx, dy, magnitude), then
the duration, 190 numbers (`docs/architecture.md`, section 4.3). The SVM sees
the numbers as one flat vector.

**Feature scaling.** The values differ in scale (displacements are fractions
of a frame-height, the duration is seconds), and a kernel compares gestures
by distance, so an unscaled input with a large range would dominate it. The
trainer standardizes every one of the 190 inputs to zero mean and unit
standard deviation, using the mean and standard deviation of the training set
it is given. An input with a standard deviation of zero is given a deviation
of 1, which leaves it unscaled. The means and deviations are saved with the
model and applied before the kernel at inference.

### 3.2 Pairwise SVMs

```text
 190 inputs --> scale --> kernel with the support vectors
                                   |
                 one decision value per pair of labels (21 for 7 labels)
                                   |
                 calibration: linear map --> softmax
                                   |
                       one probability per label
```

- For every pair of labels, one binary SVM is trained on the gestures of
  those two labels (one-versus-one). With L labels there are L(L-1)/2 pairs,
  21 for 7 labels. One-versus-one is the scheme of the standard solver and
  keeps each binary problem small.
- The pairwise SVMs share one set of **support vectors**: the training
  gestures that lie on or inside a margin. Each support vector has a
  coefficient in each pair it takes part in, and each pair has an intercept.
- The **decision value** of a pair for a gesture is the sum, over the support
  vectors of the pair's two labels, of the coefficient times the kernel
  between the gesture and the support vector, plus the intercept of the pair.
  Its sign says which of the two labels the gesture is closer to, and its size
  how far it is from the boundary.
- The **kernel** compares two scaled gestures u and v:

| Kernel | Value |
|---|---|
| `rbf` | exp(-gamma times the squared distance between u and v) |
| `poly` | (gamma times the dot product of u and v, plus coef0) to the degree |
| `linear` | the dot product of u and v |

`rbf` is the default: it measures similarity by distance, which suits
gestures that differ by small changes of shape, and it worked best in a first
measurement. `poly` and `linear` are offered for comparison.

### 3.3 Calibration

An SVM gives decision values, while the framework needs a probability for
every label, and the confidence threshold relies on those probabilities.
The **calibration layer** maps the vector of pairwise decision values to
probabilities with a multinomial logistic regression: a linear map from the
decision values to one score per label, followed by a softmax. The
probabilities sum to 1, and the confidence is the largest probability, as for
every family.

The layer is fitted on decision values that the SVM gives for gestures it was
not trained on, because decision values on its own training gestures are
overconfident:

1. The training set is split into `calibrationFolds` folds, stratified by
   label, with the seed.
2. For each fold, an SVM with the same hyperparameters is trained on the other
   folds and gives the decision values of the fold. Every training gesture
   thus gets out-of-fold decision values.
3. The logistic regression is fitted on these decision values and the true
   labels, with an L2 penalty whose inverse strength is `calibrationC`.
4. The SVM that is saved is then trained on the whole training set. The
   calibration layer is applied to its decision values.

Only the training set is used. The evaluation set is never used to decide
anything. With two labels there is one decision value and the logistic
regression is binary; it is saved in the same form as for more labels, with
a score of zero for the first label.

### 3.4 Hyperparameters

| Name | Kind | Default | Range or choices | Meaning |
|---|---|---|---|---|
| `kernel` | choice | `rbf` | `rbf`, `poly`, `linear` | Kernel function |
| `c` | float | 10 | 0.001 to 1000 | Margin penalty |
| `gamma` | float | 0.005 | 0.00001 to 10 | Kernel width |
| `degree` | int | 3 | 2 to 5 | Polynomial degree |
| `coef0` | float | 1.0 | 0 to 10 | Polynomial constant term |
| `tolerance` | float | 0.001 | 0.00001 to 0.1 | Solver stopping tolerance |
| `maxIterations` | int | 1000000 | 1000 to 10000000 | Solver iteration limit |
| `calibrationC` | float | 1.0 | 0.001 to 1000 | Inverse calibration penalty |
| `calibrationFolds` | int | 5 | 2 to 10 | Folds for calibration |

- `c` trades the width of the margin against errors on the training set: a
  large value fits the training set more tightly.
- `gamma` is used by `rbf` and `poly`; `degree` and `coef0` only by `poly`.
  A hyperparameter that the kernel does not use is accepted and ignored.
  `gamma` is a number, not a rule such as "scale": on standardized inputs the
  usual rule gives 1/190, about 0.005, which is the default.
- `maxIterations` bounds the solver, so that a hyperparameter candidate that
  does not converge cannot stall an exploration. A fit that reaches the limit
  is reported by a metric (section 4).
- `calibrationC` sets how confident the probabilities may become. A large
  value lets the calibration grow sharper, which lowers the log loss on spells
  but may also raise the confidence given to motions that are not spells.

The trainer validates the values as the framework requires and rejects an
unknown name, a wrong kind or a value out of range with an error that names
the hyperparameter.

`kernel`, `c` and `gamma` matter most; `calibrationC` matters for the
probabilities; the rest have defaults that suit most spaces.

## 4. Training

The trainer is given a training set and an evaluation set and knows nothing
about folds.

1. **Scale.** It computes the means and deviations from the training set and
   scales both sets with them.
2. **Calibrate.** It computes out-of-fold decision values on the training set
   and fits the calibration layer (section 3.3).
3. **Fit.** It trains the pairwise SVMs on the whole training set.
4. **Evaluate.** It gives the probabilities for the evaluation set, through
   the same classifier that inference uses, and the framework computes the
   metrics.

The solver itself makes no random choices. The calibration folds are drawn
with the seed of the run, so the same data, hyperparameters and seed give the
same model on the same machine.

**Metrics.** The trainer reports the standard metrics and these of its own:

| Metric | Meaning |
|---|---|
| `macro_precision` | Precision averaged over labels |
| `macro_recall` | Recall averaged over labels |
| `support_vector_count` | Support vectors of the saved SVM |
| `calibration_log_loss` | Log loss of the calibration fit |
| `iteration_limit_hits` | Fits that stopped at `maxIterations` |

`macro_precision` and `macro_recall` are computed on the evaluation set like
`macro_f1`, over the labels present in it; a label that is never predicted
has a precision of 0. `calibration_log_loss` is the log loss of the
calibration layer on the out-of-fold decision values, a measure taken on the
training set alone. `iteration_limit_hits` counts the fits of the calibration
folds and the final fit that reached the limit; it is 0 when every fit
converged. `time_per_gesture_ms` is measured through the same numpy classifier
that inference uses.

## 5. Cost of an exploration

Each hyperparameter candidate and fold trains `calibrationFolds` + 1 SVMs and
one logistic regression. In a measurement on one training fold of the real
data (4,544 gestures, 7 labels, a laptop CPU), one SVM trained in 0.1 to 1.6
seconds, depending on `c` and `gamma`, and the whole fit with calibration in
under 2 seconds for the default values. With 5 folds and 32 hyperparameter
candidates an exploration therefore takes minutes, as N4 requires. Large
`gamma` and small `c` keep more support vectors and train slowest. The
explorer prints the number of candidates before it starts.

## 6. Experiment definitions

A definition is a file in `experiments/svm/` in the format of
`training/docs/design.md`, section 7. Two are provided:

- `svm-coarse`: a wide search over the kernel, the margin penalty and the
  kernel width, to find the region that works:

```json
{
  "formatVersion": 1,
  "name": "svm-coarse",
  "family": "svm",
  "validation": {"scheme": "kFold", "folds": 5},
  "comparator": {
    "name": "byMetric",
    "settings": {"metric": "log_loss", "direction": "min"}
  },
  "hyperparameters": {
    "kernel": ["rbf", "poly"],
    "c": {"min": 0.1, "max": 100, "count": 4, "type": "log"},
    "gamma": {"min": 0.0001, "max": 0.1, "count": 4, "type": "log"}
  }
}
```

  This gives 32 candidates. `linear` is left out because it ignores `gamma`,
  so each of its values would be trained four times; it can be explored in a
  definition of its own.

- `svm-fine`: a narrow search around the best candidate of a coarse run,
  adding `calibrationC`. It is provided with values around the defaults
  (`rbf`, `c` from 3 to 30, `gamma` from 0.002 to 0.01, both a log range of 3,
  and `calibrationC` of 0.1, 1 and 10, 27 candidates) and is edited by hand
  after reading the coarse report.

The comparator ranks by `log_loss`, as for the MLP: log loss scores the
probabilities, which the confidence threshold relies on, and separates
candidates that tie on accuracy. Metric names are snake case, as in the
results files.

## 7. Saved model

The trainer saves into the classifier folder (`models/svm/<model id>/`), in
the form of `lib/docs/design.md`, section 13:

- `classifier.json`: the common fields, with the family `svm`, and the
  hyperparameter values.
- `model.npz` is a single file of arrays, with no code and no pickled
  objects. With L labels, P = L(L-1)/2 pairs and S support vectors:

| Array | Shape | Content |
|---|---|---|
| `means`, `deviations` | 190 | Scaling values |
| `supportVectors` | S by 190 | Support vectors, scaled, by label |
| `supportCounts` | L | Support vectors of each label |
| `dualCoefficients` | L-1 by S | Coefficients of the pairwise SVMs |
| `intercepts` | P | Intercept of each pair |
| `kernel` | scalar | `rbf`, `poly` or `linear` |
| `gamma`, `coef0` | scalar | Kernel values |
| `degree` | scalar | Kernel degree |
| `calibrationWeights` | P by L | Calibration linear map |
| `calibrationBiases` | L | Calibration offsets |

The labels are in the order of `classifier.json`. The support vectors are
grouped by label in that order, `supportCounts` giving the size of each group.
Pairs are ordered (first, second), (first, third), and so on, then (second,
third). The coefficients follow the standard one-versus-one layout: in the pair
of labels i and j (i before j), a support vector of label i uses the
coefficient in row j - 1, and a support vector of label j the coefficient in
row i. The decision value of a pair is computed as in section 3.2, and the
probabilities are the softmax of the decision values times
`calibrationWeights`, plus `calibrationBiases`.

**Inference.** The SVM classifier in the shared library loads the arrays,
scales the gesture, computes the kernel between it and every support vector,
the decision value of each pair, and the calibrated probabilities. It needs
numpy only. A batch is a few matrix products, so batch and single predictions
agree. The trainer predicts with this same classifier, built from its arrays in
memory, so the metrics describe what inference computes. Its decision values
equal those of the solver to within rounding, which the tests check.

The solver library is therefore not an optional dependency of the shared
library: it is a dependency of the training tool only. The SVM classifier
loads on any installation of the library. A model of about 700 support vectors
is about 1 MB.

## 8. Decisions

| Decision | Reason |
|---|---|
| scikit-learn for training | Standard, reliable SVM solver (libsvm) |
| Arrays, not the solver's object | Inference needs no solver library (N6) |
| Standardize inputs | Kernels compare by distance |
| One-versus-one | The solver's scheme; small binary problems |
| Own calibration layer | The solver's probability option is deprecated |
| Multinomial logistic calibration | One fit, sums to 1, cheap at inference |
| Calibrate on out-of-fold values | In-sample values are overconfident |
| `gamma` as a number | A kind of its own for each hyperparameter |
| Rank by log loss | The confidence threshold needs good probabilities |
| `rbf` by default | Best in a first measurement on real data |

## 9. Testing

- **Hyperparameters**: each unknown name, wrong kind and out-of-range value is
  rejected with its name; missing ones take the defaults of section 3.4.
- **Scaling**: the means and deviations come from the training set given, and
  not from the evaluation set (a test with an evaluation set of very different
  values); a constant input is left unscaled.
- **Calibration**: the calibration folds are drawn from the training set only
  and are stratified; the evaluation set takes no part in the fit.
- **Learning**: on a small synthetic set of distinct shapes, the SVM beats
  chance by a clear margin and reaches high accuracy, for each kernel.
- **Reproducibility**: two runs with the same seed give identical arrays.
- **Saved form**: the saved file holds only arrays and the kernel name and
  loads without pickle. The library classifier, loaded with no solver library
  installed, gives probabilities equal to the trainer's to within 1e-5, that
  sum to 1; batch and single predictions agree; its decision values equal the
  solver's, for two labels and for more; for a small model with values set by
  hand it gives the probabilities computed by hand, for each kernel.
- **Metrics**: the family's metrics are reported; `macro_precision` and
  `macro_recall` equal values computed by hand for a small case;
  `support_vector_count` equals the number of saved support vectors.
- **Definitions**: `svm-coarse` and `svm-fine` pass the framework's definition
  checks and enumerate the expected number of candidates.
- **Exploration**: a short exploration on the synthetic set, with a space of
  two candidates, runs through the explorer and leaves the files of
  `training/docs/design.md`, section 8.
- Real data is not used in tests.

## 10. Requirement coverage

| Requirement | Design |
|---|---|
| R3.1, R3.4 | 3.4, 4 |
| R3.2 | 4 |
| R3.6 | 3.1, 3.3, 4 |
| R3.7 | 2, 6 |
| R4 | 6 |
| N1 | 4 |
| N2 | 3.1, 3.3, 4 |
| N4 | 5 |
| N6 | 7 |
