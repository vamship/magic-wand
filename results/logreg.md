# Logistic Regression Results

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## Overview

This document gives the results of the logistic regression family on the
real gesture data: the hyperparameters chosen by exploration, and the
accuracy, macro precision, macro recall, macro F1 and confusion matrix of the
final model on the held-out test set. It also reports how well the model
rejects motions that are not spells, the cost of the runs, and how to
reproduce them. The family is designed in `training/docs/family-logreg.md`.
The full reports that the training tool wrote are linked in section 7.

## 1. Data and method

| Item | Value |
|---|---|
| Training data | 7,101 accepted gestures, 7 spells, 4 authors |
| Fingerprint | `6bfd0c2d772c` (`training-data/`) |
| Split | Random, stratified by spell, seed 42 |
| Training set | 5,680 gestures (80%) |
| Test set | 1,421 gestures (20%), 202 to 204 per spell |
| Input | Normalized gesture, 190 numbers |
| Model | Multinomial logistic regression, L2 penalty, standardized inputs |

1. `logreg-coarse` explored the penalty `c` from 0.0001 to 1000, one value
   per power of ten (8 candidates), with 5-fold cross-validation on the
   training set, ranked by log loss.
2. `logreg-fine` explored `c` from 0.3 to 3 around the best coarse value of 1
   (7 candidates), in the same way.
3. The best fine candidate was trained on the whole training set and
   evaluated once on the test set. The test set was used for nothing else.

## 2. Chosen hyperparameters

| Hyperparameter | Value |
|---|---|
| `c` | 0.646 |
| `tolerance`, `maxIterations` | 0.0001, 1,000 (defaults) |

Cross-validated log loss of this candidate: 0.0188 +/- 0.0067, accuracy 0.9945.
Six other candidates (all of the fine run) are within one standard deviation of
it: the penalty matters little between 0.3 and 3. The solver converged in about
40 iterations.

## 3. Test results

| Metric | Value |
|---|---|
| Accuracy | 0.9972 (1,417 of 1,421) |
| Macro precision | 0.9972 |
| Macro recall | 0.9972 |
| Macro F1-score | 0.9972 |
| Log loss | 0.0182 |
| Mean label AUC | 0.9996 |
| Time per gesture | 0.005 ms mean, 0.005 ms at the 95th percentile |

Macro values are the mean of the per-spell values, each spell counting
equally.

| Spell | Test gestures | Precision | Recall | F1-score |
|---|---|---|---|---|
| alohomora | 202 | 1.0000 | 0.9950 | 0.9975 |
| aparecum | 204 | 0.9951 | 1.0000 | 0.9976 |
| expelliarmus | 203 | 1.0000 | 0.9951 | 0.9975 |
| herbivicus | 203 | 1.0000 | 0.9951 | 0.9975 |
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
| herbivicus | 0 | 1 | 0 | **202** | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | **204** | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | **202** | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | **202** |

Four gestures are misclassified: a herbivicus as aparecum, an alohomora as
silencio, a silencio as revelio, and an expelliarmus as reparo.

## 5. Rejecting motions that are not spells

Each test gesture was also drawn backward, with the same speed and duration.
A backward spell counts as not a spell, so the action trigger should reject
it by its low confidence.

| Measure | Value |
|---|---|
| Rejection AUC (spells against backward spells) | 0.7583 |
| Median confidence, spells and backward spells | 1.000 and 0.993 |
| Lowest threshold with false triggers at or below 5% | None |

| Threshold | Recognized | Missed | Wrong spell | Backward triggers |
|---|---|---|---|---|
| 0.50 | 0.9972 | 0.0000 | 0.0028 | 0.9866 |
| 0.60 | 0.9965 | 0.0021 | 0.0014 | 0.9346 |
| 0.70 | 0.9965 | 0.0021 | 0.0014 | 0.8825 |
| 0.80 | 0.9944 | 0.0042 | 0.0014 | 0.8255 |
| 0.90 | 0.9894 | 0.0099 | 0.0007 | 0.7495 |
| 0.95 | 0.9775 | 0.0218 | 0.0007 | 0.6819 |
| 0.99 | 0.9247 | 0.0746 | 0.0007 | 0.5222 |

A linear model is confident on backward spells too: their median confidence
is close to that of real spells, and at a threshold of 0.95 two thirds of
them still trigger. Many are classified as one particular other spell:

| Drawn backward | Classified as (count of about 203) |
|---|---|
| alohomora | revelio 147, silencio 47 |
| aparecum | reparo 183, aparecum 21 |
| expelliarmus | reparo 108, aparecum 48 |
| herbivicus | reparo 194, revelio 7 |
| reparo | aparecum 145, reparo 28 |
| revelio | silencio 189, aparecum 12 |
| silencio | revelio 199, reparo 3 |

## 6. Cost

| Run | Candidates by folds | Time |
|---|---|---|
| `logreg-coarse` | 8 by 5 | 3 s |
| `logreg-fine` | 7 by 5 | 3 s |
| Final training and evaluation | 1 | 2.6 s |

The times are on a laptop CPU. No fit reached the iteration limit. The saved
model is a 15 KB file of arrays. It loads and predicts in an environment
where only the shared library is installed, without scikit-learn, PyTorch or
the training tool.

## 7. Reports and model

| Item | Location |
|---|---|
| Coarse exploration | `reports/logreg/exploration/20261212-204926-logreg-coarse/` |
| Fine exploration | `reports/logreg/exploration/20261212-204937-logreg-fine/` |
| Training report | `reports/logreg/training/logreg-20261212-204944/` |
| Model | `models/logreg/logreg-20261212-204944/` |

To reproduce, from the repository root:

```text
uv run wand-train explore experiments/logreg/logreg-coarse.json
uv run wand-train explore experiments/logreg/logreg-fine.json
uv run wand-train train <fine run id>
```

## 8. Limitations

- The split is random over all gestures, so the test set has the same four
  people as the training set, and gestures of one session resemble each
  other. Accuracy for a person the model has not seen is likely lower; a test
  that holds out one author would measure it.
- The model was chosen by log loss on spells only. Rejection of non-spells
  (section 5) was measured once, on the test set, and was not used to choose
  it.
