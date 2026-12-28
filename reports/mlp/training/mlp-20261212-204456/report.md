# Training report mlp-20261212-204456

- **Model**: `mlp-20261212-204456`
- **Family**: mlp
- **Source**: exploration `20261212-204256-mlp-fine`, candidate 3 ([report](../../exploration/20261212-204256-mlp-fine/report.md))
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
| hidden_layers | 2 |
| hidden_units | 128 |
| activation | relu |
| dropout | 0.1 |
| learning_rate | 0.0001 |
| weight_decay | 0.001 |
| batch_size | 64 |
| max_epochs | 400 |
| patience | 15 |

## Measures that need no threshold

| Measure | Value |
|---|---|
| Accuracy | 0.9979 |
| Macro F1 | 0.9979 |
| Log loss | 0.0129 |
| Mean label AUC | 1.0000 |
| Rejection AUC | 0.9680 |

## Label AUC

| Label | AUC |
|---|---|
| alohomora | 1.0000 |
| aparecum | 1.0000 |
| expelliarmus | 1.0000 |
| herbivicus | 1.0000 |
| reparo | 1.0000 |
| revelio | 1.0000 |
| silencio | 0.9997 |

## Precision and recall

| Label | Precision | Recall |
|---|---|---|
| alohomora | 1.0000 | 0.9950 |
| aparecum | 1.0000 | 1.0000 |
| expelliarmus | 1.0000 | 0.9951 |
| herbivicus | 1.0000 | 1.0000 |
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
| herbivicus | 0 | 0 | 0 | 203 | 0 | 0 | 0 |
| reparo | 0 | 0 | 0 | 0 | 204 | 0 | 0 |
| revelio | 0 | 0 | 0 | 0 | 0 | 202 | 0 |
| silencio | 0 | 0 | 0 | 0 | 0 | 1 | 202 |

## Timing

| Time to classify one gesture | Milliseconds |
|---|---|
| Mean | 0.0099 |
| 95th percentile | 0.0104 |

## Rates against the threshold

![Rates against the confidence threshold](figures/rates-against-threshold.png)

| Threshold | Recognized (right spell) | Misrecognized (wrong spell) | Missed (below the threshold) | Backward false trigger |
|---|---|---|---|---|
| 0.0 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.1 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.2 | 0.998 | 0.002 | 0.000 | 1.000 |
| 0.3 | 0.998 | 0.002 | 0.000 | 0.999 |
| 0.4 | 0.998 | 0.002 | 0.000 | 0.983 |
| 0.5 | 0.997 | 0.002 | 0.001 | 0.929 |
| 0.6 | 0.997 | 0.002 | 0.001 | 0.829 |
| 0.7 | 0.996 | 0.001 | 0.002 | 0.739 |
| 0.8 | 0.994 | 0.001 | 0.005 | 0.640 |
| 0.9 | 0.991 | 0.001 | 0.008 | 0.496 |
| 1.0 | 0.000 | 0.000 | 1.000 | 0.000 |

## Rejection ROC

![Rejection ROC curve](figures/rejection-roc.png)

## Threshold

The lowest threshold at which the backward false trigger rate is at or below 0.050 is 1.00. Training chooses no threshold: the model is saved without one, and the threshold is set after reading this report.
