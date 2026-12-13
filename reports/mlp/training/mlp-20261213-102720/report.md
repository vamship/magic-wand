# Training report mlp-20261213-102720

- **Model**: `mlp-20261213-102720`
- **Family**: mlp
- **Source**: exploration `20261213-101734-mlp-fine`, candidate 9 ([report](../../exploration/20261213-101734-mlp-fine/report.md))
- **Seed**: 7536
- **Test fraction**: 0.2
- **Training data fingerprint**: `6bfd0c2d772c73c2bfed28a8af6f3a3bdb62c80557edab05a9e7479a1cd80bab`
- **Training gestures**: 5680
- **Test gestures**: 1421
- **Test spell cases**: 1421
- **Test backward cases**: 1421

## Hyperparameters

| Hyperparameter | Value |
|---|---|
| hidden_layers | 1 |
| hidden_units | 128 |
| activation | relu |
| dropout | 0.1 |
| learning_rate | 0.0001 |
| weight_decay | 0.0001 |
| batch_size | 64 |
| max_epochs | 400 |
| patience | 15 |

## Measures that need no threshold

| Measure | Value |
|---|---|
| Accuracy | 0.9944 |
| Macro F1 | 0.9944 |
| Log loss | 0.0177 |
| Mean label AUC | 0.9999 |
| Rejection AUC | 0.9028 |

## Label AUC

| Label | AUC |
|---|---|
| alohomora | 0.9996 |
| aparecum | 1.0000 |
| expelliarmus | 1.0000 |
| herbivicus | 1.0000 |
| reparo | 1.0000 |
| revelio | 1.0000 |
| silencio | 1.0000 |

## Precision and recall

| Label | Precision | Recall |
|---|---|---|
| alohomora | 0.9950 | 0.9851 |
| aparecum | 0.9903 | 1.0000 |
| expelliarmus | 1.0000 | 1.0000 |
| herbivicus | 0.9951 | 0.9951 |
| reparo | 0.9950 | 0.9853 |
| revelio | 0.9950 | 0.9950 |
| silencio | 0.9902 | 1.0000 |

## Confusion matrix

Rows are the correct spell, columns the predicted spell, over the spell test cases.

| correct \ predicted | alohomora | aparecum | expelliarmus | herbivicus | reparo | revelio | silencio |
|---|---|---|---|---|---|---|---|
| alohomora | 199 | 0 | 0 | 1 | 1 | 0 | 1 |
| aparecum | 0 | 204 | 0 | 0 | 0 | 0 | 0 |
| expelliarmus | 0 | 0 | 203 | 0 | 0 | 0 | 0 |
| herbivicus | 0 | 0 | 0 | 202 | 0 | 1 | 0 |
| reparo | 1 | 2 | 0 | 0 | 201 | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | 201 | 1 |
| silencio | 0 | 0 | 0 | 0 | 0 | 0 | 203 |

## Timing

| Time to classify one gesture | Milliseconds |
|---|---|
| Mean | 0.0094 |
| 95th percentile | 0.0102 |

## Rates against the threshold

![Rates against the confidence threshold](figures/rates-against-threshold.png)

| Threshold | Recognized (right spell) | Misrecognized (wrong spell) | Missed (below the threshold) | Backward false trigger |
|---|---|---|---|---|
| 0.0 | 0.994 | 0.006 | 0.000 | 1.000 |
| 0.1 | 0.994 | 0.006 | 0.000 | 1.000 |
| 0.2 | 0.994 | 0.006 | 0.000 | 1.000 |
| 0.3 | 0.994 | 0.006 | 0.000 | 0.999 |
| 0.4 | 0.994 | 0.005 | 0.001 | 0.987 |
| 0.5 | 0.994 | 0.004 | 0.002 | 0.936 |
| 0.6 | 0.992 | 0.002 | 0.006 | 0.854 |
| 0.7 | 0.992 | 0.001 | 0.007 | 0.768 |
| 0.8 | 0.989 | 0.001 | 0.009 | 0.678 |
| 0.9 | 0.985 | 0.000 | 0.015 | 0.540 |
| 1.0 | 0.000 | 0.000 | 1.000 | 0.000 |

## Rejection ROC

![Rejection ROC curve](figures/rejection-roc.png)

## Threshold

The lowest threshold at which the backward false trigger rate is at or below 0.050 is 1.00. Training chooses no threshold: the model is saved without one, and the threshold is set after reading this report.
