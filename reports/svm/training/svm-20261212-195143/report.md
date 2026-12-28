# Training report svm-20261212-195143

- **Model**: `svm-20261212-195143`
- **Family**: svm
- **Source**: exploration `20261212-195047-svm-fine`, candidate 24 ([report](../../exploration/20261212-195047-svm-fine/report.md))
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
| kernel | poly |
| c | 10 |
| gamma | 0.03 |
| degree | 3 |
| coef0 | 1.0 |
| tolerance | 0.001 |
| max_iterations | 1000000 |
| calibration_c | 10 |
| calibration_folds | 5 |

## Measures that need no threshold

| Measure | Value |
|---|---|
| Accuracy | 0.9979 |
| Macro F1 | 0.9979 |
| Log loss | 0.0090 |
| Mean label AUC | 1.0000 |
| Rejection AUC | 0.7046 |

## Label AUC

| Label | AUC |
|---|---|
| alohomora | 1.0000 |
| aparecum | 1.0000 |
| expelliarmus | 1.0000 |
| herbivicus | 1.0000 |
| reparo | 1.0000 |
| revelio | 1.0000 |
| silencio | 0.9999 |

## Precision and recall

| Label | Precision | Recall |
|---|---|---|
| alohomora | 1.0000 | 1.0000 |
| aparecum | 0.9951 | 0.9951 |
| expelliarmus | 1.0000 | 1.0000 |
| herbivicus | 1.0000 | 0.9951 |
| reparo | 0.9951 | 1.0000 |
| revelio | 0.9951 | 1.0000 |
| silencio | 1.0000 | 0.9951 |

## Confusion matrix

Rows are the correct spell, columns the predicted spell, over the spell test cases.

| correct \ predicted | alohomora | aparecum | expelliarmus | herbivicus | reparo | revelio | silencio |
|---|---|---|---|---|---|---|---|
| alohomora | 202 | 0 | 0 | 0 | 0 | 0 | 0 |
| aparecum | 0 | 203 | 0 | 0 | 1 | 0 | 0 |
| expelliarmus | 0 | 0 | 203 | 0 | 0 | 0 | 0 |
| herbivicus | 0 | 1 | 0 | 202 | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | 204 | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | 202 | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | 202 |

## Timing

| Time to classify one gesture | Milliseconds |
|---|---|
| Mean | 0.0535 |
| 95th percentile | 0.0561 |

## Rates against the threshold

![Rates against the confidence threshold](figures/rates-against-threshold.png)

| Threshold | Recognized (right spell) | Misrecognized (wrong spell) | Missed (below the threshold) | Backward false trigger |
|---|---|---|---|---|
| 0.0 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.1 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.2 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.3 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.4 | 0.998 | 0.002 | 0.000 | 0.999 |
| 0.5 | 0.998 | 0.002 | 0.000 | 0.993 |
| 0.6 | 0.998 | 0.002 | 0.000 | 0.948 |
| 0.7 | 0.998 | 0.001 | 0.001 | 0.914 |
| 0.8 | 0.996 | 0.001 | 0.003 | 0.873 |
| 0.9 | 0.995 | 0.001 | 0.004 | 0.802 |
| 1.0 | 0.018 | 0.000 | 0.982 | 0.060 |

## Rejection ROC

![Rejection ROC curve](figures/rejection-roc.png)

## Threshold

No threshold keeps the backward false trigger rate at or below 0.050. Training chooses no threshold: the model is saved without one, and the threshold is set after reading this report.
