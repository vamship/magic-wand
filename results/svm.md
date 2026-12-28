# SVM Results

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## Overview

This document gives the results of the support vector machine (SVM) family
on the real gesture data: the hyperparameters chosen by exploration, and the
accuracy, macro precision, macro recall, macro F1 and confusion matrix of the
final model on the held-out test set. It also reports how well the model
rejects motions that are not spells, the cost of the runs, and how to
reproduce them. The family is designed in `training/docs/family-svm.md`. The
full reports that the training tool wrote are linked in section 7.

## 1. Data and method

| Item | Value |
|---|---|
| Training data | 7,101 accepted gestures, 7 spells, 4 authors |
| Fingerprint | `6bfd0c2d772c` (`training-data/`, commit `c667ca2`) |
| Split | Random, stratified by spell, seed 42 |
| Training set | 5,680 gestures (80%) |
| Test set | 1,421 gestures (20%), 202 to 204 per spell |
| Input | Normalized gesture, 190 numbers |
| Model | One-versus-one kernel SVM, calibrated probabilities |

1. `svm-coarse` explored the kernel, `c` and `gamma` (32 candidates) with
   5-fold cross-validation on the training set, ranked by log loss.
2. `svm-fine` explored the region around the best coarse candidate (27
   candidates), in the same way.
3. The best fine candidate was trained on the whole training set and
   evaluated once on the test set. The test set was used for nothing else.

## 2. Chosen hyperparameters

| Hyperparameter | Value |
|---|---|
| `kernel` | `poly` |
| `c` | 10 |
| `gamma` | 0.03 |
| `degree` | 3 |
| `coef0` | 1.0 |
| `calibrationC` | 10 |
| `calibrationFolds` | 5 |
| `tolerance`, `maxIterations` | 0.001, 1,000,000 (defaults) |

Cross-validated log loss of this candidate: 0.0085 +/- 0.0028, accuracy
0.9981. The next four candidates are within one standard deviation of it, so
their order is not reliable. The saved model has 608 support vectors.

## 3. Test results

| Metric | Value |
|---|---|
| Accuracy | 0.9979 (1,418 of 1,421) |
| Macro precision | 0.9979 |
| Macro recall | 0.9979 |
| Macro F1-score | 0.9979 |
| Log loss | 0.0090 |
| Mean label AUC | 1.0000 |
| Time per gesture | 0.054 ms mean, 0.056 ms at the 95th percentile |

Macro values are the mean of the per-spell values, each spell counting
equally.

| Spell | Test gestures | Precision | Recall | F1-score |
|---|---|---|---|---|
| alohomora | 202 | 1.0000 | 1.0000 | 1.0000 |
| aparecum | 204 | 0.9951 | 0.9951 | 0.9951 |
| expelliarmus | 203 | 1.0000 | 1.0000 | 1.0000 |
| herbivicus | 203 | 1.0000 | 0.9951 | 0.9975 |
| reparo | 204 | 0.9951 | 1.0000 | 0.9976 |
| revelio | 202 | 0.9951 | 1.0000 | 0.9975 |
| silencio | 203 | 1.0000 | 0.9951 | 0.9975 |

## 4. Confusion matrix

Rows are the true spell and columns the predicted spell, on the test set.

| True \ predicted | aloh | apar | expe | herb | repa | reve | sile |
|---|---|---|---|---|---|---|---|
| alohomora | **202** | 0 | 0 | 0 | 0 | 0 | 0 |
| aparecum | 0 | **203** | 0 | 0 | 1 | 0 | 0 |
| expelliarmus | 0 | 0 | **203** | 0 | 0 | 0 | 0 |
| herbivicus | 0 | 1 | 0 | **202** | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | **204** | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | **202** | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | **202** |

Three gestures are misclassified: an aparecum as reparo, a herbivicus as
aparecum, and a silencio as revelio.

## 5. Rejecting motions that are not spells

Each test gesture was also drawn backward, with the same speed and duration.
A backward spell counts as not a spell, so the action trigger should reject
it by its low confidence.

| Measure | Value |
|---|---|
| Rejection AUC (spells against backward spells) | 0.7046 |
| Lowest threshold with false triggers at or below 5% | None |

| Threshold | Recognized | Missed | Wrong spell | Backward triggers |
|---|---|---|---|---|
| 0.50 | 0.9979 | 0.0000 | 0.0021 | 0.9930 |
| 0.70 | 0.9979 | 0.0014 | 0.0007 | 0.9141 |
| 0.80 | 0.9965 | 0.0028 | 0.0007 | 0.8733 |
| 0.90 | 0.9951 | 0.0042 | 0.0007 | 0.8015 |
| 0.95 | 0.9923 | 0.0070 | 0.0007 | 0.7509 |

The model recognizes spells almost perfectly but cannot tell a backward spell
from a real one by its confidence: the median confidence is 0.998 for
backward spells and 1.000 for real ones. Many backward spells are classified
as one particular other spell:

| Drawn backward | Classified as (count of about 203) |
|---|---|
| revelio | silencio 152, alohomora 50 |
| silencio | revelio 173, expelliarmus 26 |
| alohomora | revelio 166, aparecum 33 |
| aparecum | reparo 153, revelio 40 |
| expelliarmus | reparo 153, aparecum 49 |

Revelio and silencio map onto each other, which suggests that some spells are
close to the reverse of others. For such pairs a backward spell may look like
a real spell, so the backward test overstates the false trigger rate of real
non-spell motions; the confidence threshold alone does not reject them in
either case.

## 6. Cost

| Run | Candidates by folds | Time |
|---|---|---|
| `svm-coarse` | 32 by 5 | 3 min 50 s |
| `svm-fine` | 27 by 5 | 44 s |
| Final training and evaluation | 1 | 3.3 s |

The times are on a laptop CPU. No fit reached the iteration limit. The saved
model is a 0.96 MB file of arrays. It loads and predicts in an environment
where only the shared library is installed, without scikit-learn, PyTorch or
the training tool.

## 7. Reports and model

| Item | Location |
|---|---|
| Coarse exploration | `reports/svm/exploration/20261212-194628-svm-coarse/` |
| Fine exploration | `reports/svm/exploration/20261212-195047-svm-fine/` |
| Training report | `reports/svm/training/svm-20261212-195143/` |
| Model | `models/svm/svm-20261212-195143/` |

To reproduce, from the repository root:

```text
uv run wand-train explore experiments/svm/svm-coarse.json
uv run wand-train explore experiments/svm/svm-fine.json
uv run wand-train train <fine run id>
```

## 8. Limitations

- The split is random over all gestures, so the test set has the same four
  people as the training set, and gestures of one session resemble each
  other. Accuracy for a person the model has not seen is likely lower; a test
  that holds out one author would measure it.
- The best fine candidate lies at the top of the `gamma` and `calibrationC`
  ranges. The coarse run scored `gamma` 0.1 worse, so the optimum is between
  0.03 and 0.1; the candidates near the top differ by less than their spread.
- The model was chosen by log loss on spells only. Rejection of non-spells
  (section 5) was measured once, on the test set, and was not used to choose
  it.
