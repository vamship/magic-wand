# Exploration 20261212-204926-logreg-coarse

- **Definition**: logreg-coarse
- **Family**: logreg
- **Validation**: k-fold, 5 folds
- **Comparator**: by log_loss
- **Seed**: 42
- **Test fraction**: 0.2
- **Training data fingerprint**: `6bfd0c2d772c73c2bfed28a8af6f3a3bdb62c80557edab05a9e7479a1cd80bab`
- **Started**: 2026-12-12T20:49:26-05:00
- **Finished**: 2026-12-12T20:49:28-05:00
- **Candidates**: 8 of 8 finished

## Hyperparameter candidates in rank order

| Rank | Candidate | c | tolerance | max_iterations | log_loss mean | log_loss std | accuracy mean | iteration_limit_hits mean | iterations_run mean | macro_f1 mean | macro_precision mean | macro_recall mean | time_per_gesture_ms mean | train_seconds mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5 | 1.0 | 0.0001 | 1000 | 0.0190 | 0.0064 | 0.9944 | 0.0000 | 36.8000 | 0.9944 | 0.9944 | 0.9944 | 0.0042 | 0.0170 |
| 2 | 4 | 0.1 | 0.0001 | 1000 | 0.0260 | 0.0056 | 0.9935 | 0.0000 | 51.8000 | 0.9935 | 0.9935 | 0.9935 | 0.0041 | 0.0231 |
| 3 | 6 | 10.0 | 0.0001 | 1000 | 0.0272 | 0.0145 | 0.9942 | 0.0000 | 22.8000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0116 |
| 4 | 7 | 100.0 | 0.0001 | 1000 | 0.0345 | 0.0171 | 0.9942 | 0.0000 | 19.2000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0099 |
| 5 | 8 | 1000.0 | 0.0001 | 1000 | 0.0360 | 0.0175 | 0.9940 | 0.0000 | 18.6000 | 0.9940 | 0.9941 | 0.9940 | 0.0041 | 0.0096 |
| 6 | 3 | 0.01 | 0.0001 | 1000 | 0.0675 | 0.0052 | 0.9914 | 0.0000 | 43.8000 | 0.9914 | 0.9914 | 0.9914 | 0.0041 | 0.0199 |
| 7 | 2 | 0.001 | 0.0001 | 1000 | 0.2294 | 0.0093 | 0.9725 | 0.0000 | 33.4000 | 0.9722 | 0.9736 | 0.9726 | 0.0041 | 0.0161 |
| 8 | 1 | 0.0001 | 0.0001 | 1000 | 0.7363 | 0.0127 | 0.9433 | 0.0000 | 19.4000 | 0.9430 | 0.9481 | 0.9433 | 0.0042 | 0.2247 |

## Effect of each hyperparameter

### c

![log_loss against c](figures/effect-c.png)
