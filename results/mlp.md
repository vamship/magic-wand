# MLP Results

> **Version** 2 | **Updated** 2026-12-27 | **Final**

> **Not the final MLP.** This file describes our MLP run with seed 42
> (`mlp-20261212-204456`). The final report, the slides and the live app use
> Vamshi's run with seed 7536, selected by `experiments/mlp/protocol.md`:
> `reports/mlp/training/mlp-20261213-102720/report.md` (test accuracy
> 0.9944, rejection AUC 0.903) and the model `models/mlp/mlp-20261213-102720`.

## Overview

This document gives the results of the multilayer perceptron (MLP) family
on the real gesture data: the hyperparameters chosen by exploration, and the
accuracy, macro precision, macro recall, macro F1 and confusion matrix of the
final model on the held-out test set. It also reports how well the model
rejects motions that are not spells, the cost of the runs, and how to
reproduce them. The family is designed in `training/docs/family-mlp.md`. The
full reports that the training tool wrote are linked in section 7.

## 1. Data and method

| Item | Value |
|---|---|
| Training data | 7,101 accepted gestures, 7 spells, 4 authors |
| Fingerprint | `6bfd0c2d772c` (`training-data/`) |
| Split | Random, stratified by spell, seed 42 |
| Training set | 5,680 gestures (80%) |
| Test set | 1,421 gestures (20%), 202 to 204 per spell |
| Input | Normalized gesture, 190 numbers |
| Model | Fully connected network with ReLU, softmax output |

1. `mlp-coarse` explored the number of layers, the units per layer and the
   learning rate (27 candidates) with 5-fold cross-validation on the
   training set, ranked by log loss. An earlier run of it was made on data
   that has since been rebuilt, so it was repeated.
2. `mlp-fine` explored the region around the best coarse candidate (12
   candidates: learning rate, dropout and weight decay), with `maxEpochs`
   raised from 200 to 400 because one coarse fit had stopped at the limit.
3. The best fine candidate was trained on the whole training set and
   evaluated once on the test set. The test set was used for nothing else.

## 2. Chosen hyperparameters

| Hyperparameter | Value |
|---|---|
| `hiddenLayers` | 2 |
| `hiddenUnits` | 128 |
| `activation` | `relu` |
| `dropout` | 0.1 |
| `learningRate` | 0.0001 |
| `weightDecay` | 0.001 |
| `batchSize` | 64 |
| `maxEpochs`, `patience` | 400, 15 |

Cross-validated log loss of this candidate: 0.0130 +/- 0.0044, accuracy 0.9958.
It lies at the top of the `weightDecay` range, and 8 of the 11 other candidates
are within one standard deviation of it, so their order is not reliable. The
network has 41,863 weights.

## 3. Test results

| Metric | Value |
|---|---|
| Accuracy | 0.9979 (1,418 of 1,421) |
| Macro precision | 0.9979 |
| Macro recall | 0.9979 |
| Macro F1-score | 0.9979 |
| Log loss | 0.0129 |
| Mean label AUC | 1.0000 |
| Time per gesture | 0.010 ms mean, 0.010 ms at the 95th percentile |

Macro values are the mean of the per-spell values, each spell counting
equally.

| Spell | Test gestures | Precision | Recall | F1-score |
|---|---|---|---|---|
| alohomora | 202 | 1.0000 | 0.9950 | 0.9975 |
| aparecum | 204 | 1.0000 | 1.0000 | 1.0000 |
| expelliarmus | 203 | 1.0000 | 0.9951 | 0.9975 |
| herbivicus | 203 | 1.0000 | 1.0000 | 1.0000 |
| reparo | 204 | 0.9951 | 1.0000 | 0.9976 |
| revelio | 202 | 0.9951 | 1.0000 | 0.9975 |
| silencio | 203 | 0.9951 | 0.9951 | 0.9951 |

## 4. Confusion matrix

Rows are the true spell and columns the predicted spell, on the test set.

| True \ predicted | aloh | apar | expe | herb | repa | reve | sile |
|---|---|---|---|---|---|---|---|
| alohomora | **201** | 0 | 0 | 0 | 0 | 0 | 1 |
| aparecum | 0 | **204** | 0 | 0 | 0 | 0 | 0 |
| expelliarmus | 0 | 0 | **202** | 0 | 1 | 0 | 0 |
| herbivicus | 0 | 0 | 0 | **203** | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | **204** | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | **202** | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | **202** |

Three gestures are misclassified: an alohomora as silencio, a silencio as
revelio, and an expelliarmus as reparo.

## 5. Rejecting motions that are not spells

Each test gesture was also drawn backward, with the same speed and duration.
A backward spell counts as not a spell, so the action trigger should reject
it by its low confidence.

| Measure | Value |
|---|---|
| Rejection AUC (spells against backward spells) | 0.9680 |
| Median confidence, spells and backward spells | 1.000 and 0.898 |
| Lowest threshold with false triggers at or below 5% | None |

| Threshold | Recognized | Missed | Wrong spell | Backward triggers |
|---|---|---|---|---|
| 0.50 | 0.9972 | 0.0007 | 0.0021 | 0.9289 |
| 0.60 | 0.9972 | 0.0007 | 0.0021 | 0.8290 |
| 0.70 | 0.9965 | 0.0021 | 0.0014 | 0.7389 |
| 0.80 | 0.9937 | 0.0049 | 0.0014 | 0.6404 |
| 0.90 | 0.9909 | 0.0077 | 0.0014 | 0.4961 |
| 0.95 | 0.9866 | 0.0127 | 0.0007 | 0.3856 |
| 0.99 | 0.9613 | 0.0387 | 0.0000 | 0.1809 |

Of the four families, the MLP separates backward spells best: their median
confidence is clearly below that of real spells. A threshold of 0.99 still
lets 18% of backward spells through while missing 4% of real ones, so the
threshold alone does not reach the 5% goal. Backward spells that do pass are
mostly called one particular spell:

| Drawn backward | Classified as (count of about 203) |
|---|---|
| alohomora | revelio 131, alohomora 57 |
| aparecum | reparo 181, revelio 22 |
| expelliarmus | reparo 101, silencio 45 |
| herbivicus | reparo 167, silencio 18 |
| reparo | alohomora 103, revelio 49 |
| revelio | alohomora 133, silencio 69 |
| silencio | revelio 202, alohomora 1 |

## 6. Cost

| Run | Candidates by folds | Time |
|---|---|---|
| `mlp-coarse` | 27 by 5 | 2 min 52 s |
| `mlp-fine` | 12 by 5 | 1 min 29 s |
| Final training and evaluation | 1 | 6.5 s |

The times are on a laptop CPU. No fine fit reached the epoch limit. The saved
model is a 0.34 MB file of arrays. It loads and predicts in an environment
where only the shared library is installed, without PyTorch, scikit-learn or
the training tool.

## 7. Reports and model

| Item | Location |
|---|---|
| Coarse exploration | `reports/mlp/exploration/20261212-203939-mlp-coarse/` |
| Fine exploration | `reports/mlp/exploration/20261212-204256-mlp-fine/` |
| Training report | `reports/mlp/training/mlp-20261212-204456/` |
| Model | `models/mlp/mlp-20261212-204456/` |

To reproduce, from the repository root:

```text
uv run wand-train explore experiments/mlp/mlp-coarse.json
uv run wand-train explore experiments/mlp/mlp-fine.json
uv run wand-train train <fine run id>
```

## 8. Limitations

- The split is random over all gestures, so the test set has the same four
  people as the training set, and gestures of one session resemble each
  other. Accuracy for a person the model has not seen is likely lower; a test
  that holds out one author would measure it.
- The best candidate lies at the top of the `weightDecay` range; the
  candidates near the top differ by less than their spread.
- The model was chosen by log loss on spells only. Rejection of non-spells
  (section 5) was measured once, on the test set, and was not used to choose
  it.
