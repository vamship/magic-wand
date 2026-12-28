# Exploration 20261212-204937-logreg-fine

- **Definition**: logreg-fine
- **Family**: logreg
- **Validation**: k-fold, 5 folds
- **Comparator**: by log_loss
- **Seed**: 42
- **Test fraction**: 0.2
- **Training data fingerprint**: `6bfd0c2d772c73c2bfed28a8af6f3a3bdb62c80557edab05a9e7479a1cd80bab`
- **Started**: 2026-12-12T20:49:37-05:00
- **Finished**: 2026-12-12T20:49:39-05:00
- **Candidates**: 7 of 7 finished

## Hyperparameter candidates in rank order

| Rank | Candidate | c | tolerance | max_iterations | log_loss mean | log_loss std | accuracy mean | iteration_limit_hits mean | iterations_run mean | macro_f1 mean | macro_precision mean | macro_recall mean | time_per_gesture_ms mean | train_seconds mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 3 | 0.646330407009565 | 0.0001 | 1000 | 0.0188 | 0.0067 | 0.9945 | 0.0000 | 40.2000 | 0.9945 | 0.9946 | 0.9945 | 0.0041 | 0.0191 |
| 2 | 4 | 0.9486832980505137 | 0.0001 | 1000 | 0.0193 | 0.0068 | 0.9942 | 0.0000 | 35.4000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0164 |
| 3 | 2 | 0.44033978028662074 | 0.0001 | 1000 | 0.0194 | 0.0063 | 0.9942 | 0.0000 | 40.6000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0193 |
| 4 | 1 | 0.3 | 0.0001 | 1000 | 0.0199 | 0.0059 | 0.9940 | 0.0000 | 44.2000 | 0.9940 | 0.9941 | 0.9940 | 0.0041 | 0.2328 |
| 5 | 5 | 1.3924766500838333 | 0.0001 | 1000 | 0.0217 | 0.0083 | 0.9942 | 0.0000 | 30.6000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0145 |
| 6 | 6 | 2.0438762071738834 | 0.0001 | 1000 | 0.0224 | 0.0085 | 0.9944 | 0.0000 | 28.2000 | 0.9944 | 0.9944 | 0.9944 | 0.0041 | 0.0136 |
| 7 | 7 | 3.0 | 0.0001 | 1000 | 0.0238 | 0.0098 | 0.9942 | 0.0000 | 26.4000 | 0.9942 | 0.9942 | 0.9942 | 0.0041 | 0.0128 |

## Effect of each hyperparameter

### c

![log_loss against c](figures/effect-c.png)
