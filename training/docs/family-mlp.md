# Classifier Family: MLP - Design

> **Version** 1 | **Updated** 2026-12-01 | **Draft**

## 1. Overview

This document describes the neural network family of classifiers, a multilayer
perceptron (MLP), and the trainer that trains it. After reading it you will
know the network, its hyperparameters and defaults, how it is trained and
stopped, what it saves, how inference runs it without a neural network
library, the experiment definitions that explore it, and how it is tested. The
framework it plugs into is in `training/docs/design.md` (sections 6 to 8); the
form of a saved classifier is in `lib/docs/design.md`, section 13.

The family has to meet four constraints that the framework sets:

- It reads the fixed 190-number normalized gesture and outputs a probability
  for every label, like every family.
- Everything it learns from data, including the feature scaling and the
  stopping point, comes from the training set it is given (no leakage).
- It trains on a laptop in a time that allows an exploration of many
  hyperparameter candidates, with about 7,000 gestures and 7 labels.
- Inference must not need the training library.

The design meets them with a small fully connected network trained with a
neural network library (PyTorch) that only the training tool installs, a
validation share cut from the training set to decide when to stop, and a
saved model that is plain arrays of weights, which the shared library
evaluates with numpy alone.

## 2. Components

- **MLP trainer**: The trainer of the family. It is a subclass of the common
  trainer (`training/docs/design.md`, section 6) and adds the network, the
  training loop and the family's own metrics.
- **MLP classifier** (shared library): Loads a saved MLP and predicts. It
  implements the network's forward pass with numpy and registers itself as
  the loader of the family `mlp`.
- **Experiment definitions**: Files in `experiments/mlp/` that explore the
  hyperparameters of section 3.3.

The trainer fits and saves; the classifier loads and predicts. They share only
the saved form (section 7), so the library has no dependency on the training
library.

## 3. The model

### 3.1 Input

The input is the normalized gesture: 63 steps of (dx, dy, magnitude), then
the duration, 190 numbers (`docs/architecture.md`, section 4.3). The network
sees the numbers as one flat vector. It is not told that they form steps in
order; it learns that from the data.

**Feature scaling.** The values differ in scale (displacements are fractions
of a frame-height, the duration is seconds), and a network trains poorly on
unscaled inputs. The trainer standardizes every one of the 190 inputs to zero
mean and unit standard deviation, using the mean and standard deviation of
the training set it is given. An input with a standard deviation of zero is
given a deviation of 1, which leaves it unscaled. The means and deviations
are saved with the model and applied before the first layer at inference.

### 3.2 Network

```text
 190 inputs --> scale --> [ Linear --> activation --> dropout ] x L
                                                          |
                                         Linear (to labels) --> softmax
                                                          |
                                         one probability per label
```

- The network has `hiddenLayers` hidden layers, all of width `hiddenUnits`.
  Each is a linear layer, the activation and dropout.
- The last layer is linear, with one output per label, followed by softmax.
  The probabilities sum to 1.
- The confidence is the largest probability, as for every family.
- Weights start from a seeded random initialization suited to the activation:
  He for `relu`, Glorot for `tanh`. Biases start at zero.

### 3.3 Hyperparameters

| Name | Kind | Default | Range or choices | Meaning |
|---|---|---|---|---|
| `hiddenLayers` | int | 2 | 1 to 6 | Number of hidden layers |
| `hiddenUnits` | int | 128 | 4 to 1024 | Width of each hidden layer |
| `activation` | choice | `relu` | `relu`, `tanh` | Hidden activation |
| `dropout` | float | 0.1 | 0 to 0.8 | Hidden outputs dropped in training |
| `learningRate` | float | 0.001 | 0.00001 to 0.1 | Optimizer step size |
| `weightDecay` | float | 0.0001 | 0 to 0.1 | L2 penalty on the weights |
| `batchSize` | int | 64 | 8 to 1024 | Gestures per update |
| `maxEpochs` | int | 200 | 1 to 2000 | Limit on passes over the data |
| `patience` | int | 15 | 1 to 200 | Epochs without gain before stop |

The optimizer is Adam. It is not a hyperparameter, because it needs little
tuning on a problem of this size. The trainer validates the values as the
framework requires and rejects an unknown name, a wrong kind or a value out of
range with an error that names the hyperparameter.

Hyperparameters that change the size of the network (`hiddenLayers`,
`hiddenUnits`) and the step size (`learningRate`) matter most; the rest have
defaults that suit most spaces.

## 4. Training

The trainer is given a training set and an evaluation set and knows nothing
about folds.

1. **Scale.** It computes the means and deviations from the training set and
   scales both sets with them.
2. **Hold out.** It sets aside 10% of the training set, stratified by label,
   as the **stopping set**. The rest is the **fitting set**. The stopping set
   is drawn from the training set only; the evaluation set is never used to
   decide anything.
3. **Fit.** Each epoch, it shuffles the fitting set with the seed and updates
   the network in batches with cross-entropy loss. After each epoch it
   computes the log loss on the stopping set.
4. **Stop.** Training ends when the stopping-set log loss has not improved for
   `patience` epochs, or at `maxEpochs`. The network keeps the weights of the
   epoch with the lowest stopping-set log loss, not the last epoch.
5. **Evaluate.** It gives the probabilities for the evaluation set and the
   framework computes the metrics.

The stopping point is learned from data, so it is part of what the training
set provides and is saved with the model (section 7). The network is not
retrained on the stopping set afterwards; the 10% is the price of an honest
stopping rule.

**Reproducibility.** Initialization, the shuffles, the stopping split and
dropout use the seed of the run, and training runs on the CPU with
deterministic operations. The same data, hyperparameters and seed give the
same model on the same machine. Results may differ in the last digits between
machines, so the requirement of exact repeatability (N1) holds per machine.

**Metrics.** The trainer reports the standard metrics and these of its own:

| Metric | Meaning |
|---|---|
| `epochs_run` | Epochs trained, including those without improvement |
| `best_epoch` | Epoch of the kept weights |
| `stopping_log_loss` | Stopping-set log loss at the kept epoch |
| `parameter_count` | Number of weights and biases |

`time_per_gesture_ms` is measured through the same numpy forward pass that
inference uses, so it shows what the live system pays.

## 5. Cost of an exploration

An exploration trains one network per hyperparameter candidate and fold. With
5 folds and 45 candidates that is 225 networks. A network of the default size
has about 40,000 weights, and 5,100 fitting gestures, so an epoch takes a
fraction of a second on a laptop CPU and a network trains in seconds to a
minute. The explorer prints the number of candidates before it starts, so
the cost is known up front. Exploration runs are kept as they go, so an
interrupted one keeps its results (`training/docs/design.md`, section 8).

## 6. Experiment definitions

A definition is a file in `experiments/mlp/` in the format of
`training/docs/design.md`, section 7. Two are provided:

- `mlp-coarse`: a wide search over the size and the step size, to find the
  region that works:

```json
{
  "formatVersion": 1,
  "name": "mlp-coarse",
  "family": "mlp",
  "validation": {"scheme": "kFold", "folds": 5},
  "comparator": {
    "name": "byMetric",
    "settings": {"metric": "log_loss", "direction": "min"}
  },
  "hyperparameters": {
    "hiddenLayers": [1, 2, 3],
    "hiddenUnits": [64, 128, 256],
    "learningRate": {"min": 0.0001, "max": 0.01, "count": 3, "type": "log"}
  }
}
```

  This gives 27 candidates.

- `mlp-fine`: a narrow search around the best candidate of a coarse run,
  adding `dropout` and `weightDecay`. It is provided with values around the
  defaults (2 layers of 128 units, `dropout` of 0, 0.1 and 0.3, and a
  `weightDecay` of 0.00001, 0.0001 and 0.001, 9 candidates) and is edited by
  hand after reading the coarse report.

The comparator ranks by `log_loss`. Log loss scores the probabilities, which
the confidence threshold relies on, and separates candidates that tie on
accuracy. A definition may use `accuracy` instead. Metric names are snake
case, as in the results files.

## 7. Saved model

The trainer saves into the classifier folder (`models/mlp/<model id>/`), in
the form of `lib/docs/design.md`, section 13:

- `classifier.json`: the common fields, with the family `mlp`, and the
  hyperparameter values.
- `model.npz` is a single file of arrays, with no code and no pickled
  objects:
  - `means` and `deviations`: the 190 scaling values each;
  - `weights0`, `biases0`, `weights1`, `biases1`, ...: the linear layers in
    order, the last one having one output per label. A weights array has one row
    per input and one column per output;
  - `activation`: the name, `relu` or `tanh`.

Dropout is a training device and is not saved. The weights are those of the
best epoch (section 4).

**Inference.** The MLP classifier in the shared library loads the arrays,
scales the gesture with the saved means and deviations, applies each linear
layer and activation, and applies a softmax to the last output. It needs numpy
only. A batch is a matrix product per layer, so batch and single predictions
agree. The trainer predicts with this same classifier, built from its arrays in
memory, so the metrics describe what inference computes.

The network library is therefore not an optional dependency of the shared
library at all: it is a dependency of the training tool, declared in its
`pyproject.toml`. The MLP classifier loads on any installation of the library.

## 8. Decisions

| Decision | Reason |
|---|---|
| PyTorch for training | Standard, seedable, and flexible if the network grows |
| Weights as numpy arrays | Inference needs no network library (N6) |
| Standardize inputs | The 190 values differ in scale |
| Stopping set, 10% of training | Early stopping without touching the test set |
| Keep best-epoch weights | The last epoch has usually started to overfit |
| Adam, not tuned | Little to gain on a network this size |
| Rank by log loss | The confidence threshold needs good probabilities |
| CPU, deterministic | Reproducible results; the network is small |
| Fully connected layers only | Short fixed input; others are other families |

## 9. Testing

- **Hyperparameters**: each unknown name, wrong kind and out-of-range value is
  rejected with its name; missing ones take the defaults of section 3.3.
- **Scaling**: the means and deviations come from the training set given, and
  not from the evaluation set (a test with an evaluation set of very different
  values); a constant input is left unscaled.
- **Stopping**: the stopping set is drawn from the training set only, is
  stratified, and never overlaps the fitting set; on data where the loss
  stops improving, training ends `patience` epochs later and keeps the best
  epoch; `maxEpochs` ends training when set low.
- **Learning**: on a small synthetic set of distinct shapes, the network
  beats chance by a clear margin and reaches high accuracy.
- **Reproducibility**: two runs with the same seed give identical weights;
  different seeds give different ones.
- **Saved form**: the saved file holds only arrays and the activation name and
  loads without pickle. The library classifier, loaded with no network library
  installed, gives probabilities equal to the trainer's to within 1e-5, that
  sum to 1; batch and single predictions agree.
- **Metrics**: `epochs_run`, `best_epoch`, `stopping_log_loss` and
  `parameter_count` are reported; `parameter_count` equals the count computed by
  hand for a small network.
- **Definitions**: `mlp-coarse` and `mlp-fine` pass the framework's definition
  checks and enumerate the expected number of candidates.
- **Exploration**: a short exploration on the synthetic set, with a space of
  two candidates, runs through the explorer and leaves the files of
  `training/docs/design.md`, section 8.
- Real data is not used in tests.

## 10. Requirement coverage

| Requirement | Design |
|---|---|
| R3.1, R3.4 | 3.3, 4 |
| R3.6 | 3.1, 4 |
| R3.7 | 2, 6 |
| R4 | 6 |
| N1 | 4 |
| N2 | 3.1, 4 |
| N4 | 5 |
| N6 | 7 |
