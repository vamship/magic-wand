# Training report logreg-20261212-204944

- **Model**: `logreg-20261212-204944`
- **Family**: logreg
- **Source**: exploration `20261212-204937-logreg-fine`, candidate 3 ([report](../../exploration/20261212-204937-logreg-fine/report.md))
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
| c | 0.646330407009565 |
| tolerance | 0.0001 |
| max_iterations | 1000 |

## Measures that need no threshold

| Measure | Value |
|---|---|
| Accuracy | 0.9972 |
| Macro F1 | 0.9972 |
| Log loss | 0.0182 |
| Mean label AUC | 0.9996 |
| Rejection AUC | 0.7583 |

## Label AUC

| Label | AUC |
|---|---|
| alohomora | 1.0000 |
| aparecum | 1.0000 |
| expelliarmus | 1.0000 |
| herbivicus | 1.0000 |
| reparo | 1.0000 |
| revelio | 0.9998 |
| silencio | 0.9972 |

## Precision and recall

| Label | Precision | Recall |
|---|---|---|
| alohomora | 1.0000 | 0.9950 |
| aparecum | 0.9951 | 1.0000 |
| expelliarmus | 1.0000 | 0.9951 |
| herbivicus | 1.0000 | 0.9951 |
| reparo | 0.9951 | 1.0000 |
| revelio | 0.9951 | 1.0000 |
| silencio | 0.9951 | 0.9951 |

## Confusion matrix

Rows are the correct spell, columns the predicted spell, over the spell test cases.

| correct \ predicted | alohomora | aparecum | expelliarmus | herbivicus | reparo | revelio | silencio |
|---|---|---|---|---|---|---|---|
| alohomora | 201 | 0 | 0 | 0 | 0 | 0 | 1 |
| aparecum | 0 | 204 | 0 | 0 | 0 | 0 | 0 |
| expelliarmus | 0 | 0 | 202 | 0 | 1 | 0 | 0 |
| herbivicus | 0 | 1 | 0 | 202 | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | 204 | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | 202 | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | 202 |

## Timing

| Time to classify one gesture | Milliseconds |
|---|---|
| Mean | 0.0049 |
| 95th percentile | 0.0051 |

## Rates against the threshold

![Rates against the confidence threshold](figures/rates-against-threshold.png)

| Threshold | Recognized (right spell) | Misrecognized (wrong spell) | Missed (below the threshold) | Backward false trigger |
|---|---|---|---|---|
| 0.0 | 0.997 | 0.003 | 0.000 | 1.000 |
| 0.1 | 0.997 | 0.003 | 0.000 | 1.000 |
| 0.2 | 0.997 | 0.003 | 0.000 | 1.000 |
| 0.3 | 0.997 | 0.003 | 0.000 | 0.999 |
| 0.4 | 0.997 | 0.003 | 0.000 | 0.996 |
| 0.5 | 0.997 | 0.003 | 0.000 | 0.987 |
| 0.6 | 0.996 | 0.001 | 0.002 | 0.935 |
| 0.7 | 0.996 | 0.001 | 0.002 | 0.882 |
| 0.8 | 0.994 | 0.001 | 0.004 | 0.825 |
| 0.9 | 0.989 | 0.001 | 0.010 | 0.749 |
| 1.0 | 0.000 | 0.000 | 1.000 | 0.000 |

## Rejection ROC

![Rejection ROC curve](figures/rejection-roc.png)

## Threshold

The lowest threshold at which the backward false trigger rate is at or below 0.050 is 1.00. Training chooses no threshold: the model is saved without one, and the threshold is set after reading this report.
