# Random Forest Results

> **Version** 1 | **Updated** 2026-12-12 | **Draft**

## Overview

This document gives the results of the random forest family on the real
gesture data: the hyperparameters chosen by exploration, and the accuracy,
macro precision, macro recall, macro F1 and confusion matrix of the final
model on the held-out test set. It also reports how well the model rejects
motions that are not spells, the cost of the runs, and how to reproduce
them. The family is designed in `training/docs/family-forest.md`. The full
reports that the training tool wrote are linked in section 7.

## 1. Data and method

| Item | Value |
|---|---|
| Training data | 7,101 accepted gestures, 7 spells, 4 authors |
| Fingerprint | `6bfd0c2d772c` (`training-data/`) |
| Split | Random, stratified by spell, seed 42 |
| Training set | 5,680 gestures (80%) |
| Test set | 1,421 gestures (20%), 202 to 204 per spell |
| Input | Normalized gesture, 190 numbers |
| Model | Random forest of decision trees, unscaled inputs |

1. `forest-coarse` explored the number of trees, the smallest leaf, the share
   of inputs tried at each split and the split criterion (36 candidates)
   with 5-fold cross-validation on the training set, ranked by log loss.
2. `forest-fine` explored the region around the best coarse candidate (9
   candidates: 300, 600 and 1,000 trees, and a share of inputs from 0.15 to
   0.6), in the same way.
3. The best fine candidate was trained on the whole training set and
   evaluated once on the test set. The test set was used for nothing else.

## 2. Chosen hyperparameters

| Hyperparameter | Value |
|---|---|
| `treeCount` | 1,000 |
| `featureFraction` | 0.15 (28 of 190 inputs per split) |
| `criterion` | `entropy` |
| `minSamplesLeaf` | 1 |
| `maxDepth` | 0 (no limit) |
| `bootstrap` | true |

Cross-validated log loss of this candidate: 0.0474 +/- 0.0043, accuracy 0.9935.
Forests of 300 and 600 trees with the same share of inputs score 0.0476 and
0.0475, within the spread: more trees changed little. The saved forest has
160,690 nodes, and its trees are 9 levels deep on average.

## 3. Test results

| Metric | Value |
|---|---|
| Accuracy | 0.9979 (1,418 of 1,421) |
| Macro precision | 0.9979 |
| Macro recall | 0.9979 |
| Macro F1-score | 0.9979 |
| Log loss | 0.0401 |
| Mean label AUC | 0.9999 |
| Time per gesture | 0.145 ms mean, 0.175 ms at the 95th percentile |

Macro values are the mean of the per-spell values, each spell counting
equally.

| Spell | Test gestures | Precision | Recall | F1-score |
|---|---|---|---|---|
| alohomora | 202 | 0.9902 | 1.0000 | 0.9951 |
| aparecum | 204 | 1.0000 | 1.0000 | 1.0000 |
| expelliarmus | 203 | 1.0000 | 1.0000 | 1.0000 |
| herbivicus | 203 | 1.0000 | 1.0000 | 1.0000 |
| reparo | 204 | 1.0000 | 1.0000 | 1.0000 |
| revelio | 202 | 0.9951 | 1.0000 | 0.9975 |
| silencio | 203 | 1.0000 | 0.9852 | 0.9926 |

## 4. Confusion matrix

Rows are the true spell and columns the predicted spell, on the test set.

| True \ predicted | aloh | apar | expe | herb | repa | reve | sile |
|---|---|---|---|---|---|---|---|
| alohomora | **202** | 0 | 0 | 0 | 0 | 0 | 0 |
| aparecum | 0 | **204** | 0 | 0 | 0 | 0 | 0 |
| expelliarmus | 0 | 0 | **203** | 0 | 0 | 0 | 0 |
| herbivicus | 0 | 0 | 0 | **203** | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | **204** | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | **202** | 0 |
| silencio | 2 | 0 | 0 | 0 | 0 | 1 | **200** |

Three gestures are misclassified: a silencio as revelio, a silencio as
alohomora, and a silencio as alohomora.

## 5. Rejecting motions that are not spells

Each test gesture was also drawn backward, with the same speed and duration.
A backward spell counts as not a spell, so the action trigger should reject
it by its low confidence.

| Measure | Value |
|---|---|
| Rejection AUC (spells against backward spells) | 0.9945 |
| Median confidence, spells and backward spells | 0.998 and 0.372 |
| Lowest threshold with false triggers at or below 5% | 0.60 |

| Threshold | Recognized | Missed | Wrong spell | Backward triggers |
|---|---|---|---|---|
| 0.50 | 0.9894 | 0.0091 | 0.0014 | 0.1949 |
| 0.60 | 0.9810 | 0.0176 | 0.0014 | 0.0493 |
| 0.70 | 0.9740 | 0.0260 | 0.0000 | 0.0000 |
| 0.80 | 0.9613 | 0.0387 | 0.0000 | 0.0000 |
| 0.90 | 0.9240 | 0.0760 | 0.0000 | 0.0000 |
| 0.95 | 0.8628 | 0.1372 | 0.0000 | 0.0000 |
| 0.99 | 0.6932 | 0.3068 | 0.0000 | 0.0000 |

The forest is the only family that rejects backward spells by its
confidence: their median confidence is far below that of real spells, and
from a threshold of 0.70 no backward spell triggers, while 97% of real
spells are still recognized. Its probabilities are softer than those of the
other families, so a high threshold also misses more real spells. Whatever
their confidence, backward spells are mostly given the label reparo:

| Drawn backward | Classified as (count of about 203) |
|---|---|
| alohomora | reparo 177, revelio 24 |
| aparecum | reparo 203, aparecum 1 |
| expelliarmus | reparo 193, silencio 5 |
| herbivicus | reparo 179, silencio 15 |
| reparo | reparo 170, aparecum 32 |
| revelio | reparo 185, aparecum 12 |
| silencio | revelio 153, reparo 37 |

## 6. Cost

| Run | Candidates by folds | Time |
|---|---|---|
| `forest-coarse` | 36 by 5 | 2 min 40 s |
| `forest-fine` | 9 by 5 | 6 min 55 s |
| Final training and evaluation | 1 | 12.5 s |

The times are on a laptop CPU, growing the trees on all cores. The saved model
is a 12.2 MB file of arrays, the largest of the four families, and it takes
0.15 ms per gesture, the slowest, though far below one camera frame. It loads
and predicts in an environment where only the shared library is installed,
without scikit-learn, PyTorch or the training tool.

## 7. Reports and model

| Item | Location |
|---|---|
| Coarse exploration | `reports/forest/exploration/20261212-204947-forest-coarse/` |
| Fine exploration | `reports/forest/exploration/20261212-205241-forest-fine/` |
| Training report | `reports/forest/training/forest-20261212-205957/` |
| Model | `models/forest/forest-20261212-205957/` |

To reproduce, from the repository root:

```text
uv run wand-train explore experiments/forest/forest-coarse.json
uv run wand-train explore experiments/forest/forest-fine.json
uv run wand-train train <fine run id>
```

## 8. Limitations

- The split is random over all gestures, so the test set has the same four
  people as the training set, and gestures of one session resemble each
  other. Accuracy for a person the model has not seen is likely lower; a test
  that holds out one author would measure it.
- 1,000 trees were chosen by a margin far below the spread; 300 trees would
  give a model a third the size with the same cross-validated score.
- The model was chosen by log loss on spells only. Rejection of non-spells
  (section 5) was measured once, on the test set, and was not used to choose
  it.
