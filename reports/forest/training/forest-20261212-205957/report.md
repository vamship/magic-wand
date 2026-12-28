# Training report forest-20261212-205957

- **Model**: `forest-20261212-205957`
- **Family**: forest
- **Source**: exploration `20261212-205241-forest-fine`, candidate 7 ([report](../../exploration/20261212-205241-forest-fine/report.md))
- **Seed**: 42
- **Test fraction**: 0.2
- **Training data fingerprint**: `6bfd0c2d772c73c2bfed28a8af6f3a3bdb62c80557edab05a9e7479a1cd80bab`
- **Training gestures**: 5680
- **Test gestures**: 1421
- **Test spell cases**: 1421
- **Test backward cases**: 1421

## Hyperparameters

| Hyperparameter | Value |
|---|---|
| tree_count | 1000 |
| max_depth | 0 |
| min_samples_leaf | 1 |
| feature_fraction | 0.15 |
| criterion | entropy |
| bootstrap | True |

## Measures that need no threshold

| Measure | Value |
|---|---|
| Accuracy | 0.9979 |
| Macro F1 | 0.9979 |
| Log loss | 0.0401 |
| Mean label AUC | 0.9999 |
| Rejection AUC | 0.9945 |

## Label AUC

| Label | AUC |
|---|---|
| alohomora | 1.0000 |
| aparecum | 1.0000 |
| expelliarmus | 1.0000 |
| herbivicus | 1.0000 |
| reparo | 1.0000 |
| revelio | 1.0000 |
| silencio | 0.9996 |

## Precision and recall

| Label | Precision | Recall |
|---|---|---|
| alohomora | 0.9902 | 1.0000 |
| aparecum | 1.0000 | 1.0000 |
| expelliarmus | 1.0000 | 1.0000 |
| herbivicus | 1.0000 | 1.0000 |
| reparo | 1.0000 | 1.0000 |
| revelio | 0.9951 | 1.0000 |
| silencio | 1.0000 | 0.9852 |

## Confusion matrix

Rows are the correct spell, columns the predicted spell, over the spell test cases.

| correct \ predicted | alohomora | aparecum | expelliarmus | herbivicus | reparo | revelio | silencio |
|---|---|---|---|---|---|---|---|
| alohomora | 202 | 0 | 0 | 0 | 0 | 0 | 0 |
| aparecum | 0 | 204 | 0 | 0 | 0 | 0 | 0 |
| expelliarmus | 0 | 0 | 203 | 0 | 0 | 0 | 0 |
| herbivicus | 0 | 0 | 0 | 203 | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | 204 | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | 202 | 0 |
| silencio | 2 | 0 | 0 | 0 | 0 | 1 | 200 |

## Timing

| Time to classify one gesture | Milliseconds |
|---|---|
| Mean | 0.1453 |
| 95th percentile | 0.1750 |

## Rates against the threshold

![Rates against the confidence threshold](figures/rates-against-threshold.png)

| Threshold | Recognized (right spell) | Misrecognized (wrong spell) | Missed (below the threshold) | Backward false trigger |
|---|---|---|---|---|
| 0.0 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.1 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.2 | 0.998 | 0.002 | 0.000 | 0.999 |
| 0.3 | 0.996 | 0.002 | 0.001 | 0.785 |
| 0.4 | 0.994 | 0.001 | 0.004 | 0.423 |
| 0.5 | 0.989 | 0.001 | 0.009 | 0.195 |
| 0.6 | 0.981 | 0.001 | 0.018 | 0.049 |
| 0.7 | 0.974 | 0.000 | 0.026 | 0.000 |
| 0.8 | 0.961 | 0.000 | 0.039 | 0.000 |
| 0.9 | 0.924 | 0.000 | 0.076 | 0.000 |
| 1.0 | 0.381 | 0.000 | 0.619 | 0.000 |

## Rejection ROC

![Rejection ROC curve](figures/rejection-roc.png)

## Threshold

The lowest threshold at which the backward false trigger rate is at or below 0.050 is 0.60. Training chooses no threshold: the model is saved without one, and the threshold is set after reading this report.
