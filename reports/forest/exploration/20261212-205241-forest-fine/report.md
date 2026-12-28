# Exploration 20261212-205241-forest-fine

- **Definition**: forest-fine
- **Family**: forest
- **Validation**: k-fold, 5 folds
- **Comparator**: by log_loss
- **Seed**: 42
- **Test fraction**: 0.2
- **Training data fingerprint**: `6bfd0c2d772c73c2bfed28a8af6f3a3bdb62c80557edab05a9e7479a1cd80bab`
- **Started**: 2026-12-12T20:52:41-05:00
- **Finished**: 2026-12-12T20:59:35-05:00
- **Candidates**: 9 of 9 finished

## Hyperparameter candidates in rank order

| Rank | Candidate | tree_count | max_depth | min_samples_leaf | feature_fraction | criterion | bootstrap | log_loss mean | log_loss std | accuracy mean | macro_f1 mean | macro_precision mean | macro_recall mean | mean_depth mean | node_count mean | time_per_gesture_ms mean | train_seconds mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 7 | 1000 | 0 | 1 | 0.15 | entropy | True | 0.0474 | 0.0043 | 0.9935 | 0.9935 | 0.9935 | 0.9935 | 8.8788 | 141004.8000 | 0.1565 | 6.5255 |
| 2 | 4 | 600 | 0 | 1 | 0.15 | entropy | True | 0.0475 | 0.0046 | 0.9940 | 0.9940 | 0.9940 | 0.9940 | 8.8887 | 84794.0000 | 0.1039 | 3.7151 |
| 3 | 1 | 300 | 0 | 1 | 0.15 | entropy | True | 0.0476 | 0.0047 | 0.9935 | 0.9935 | 0.9935 | 0.9935 | 8.8980 | 42508.0000 | 0.0647 | 1.9055 |
| 4 | 5 | 600 | 0 | 1 | 0.29999999999999993 | entropy | True | 0.0483 | 0.0057 | 0.9930 | 0.9929 | 0.9930 | 0.9930 | 8.5660 | 77881.6000 | 0.1011 | 7.2999 |
| 5 | 2 | 300 | 0 | 1 | 0.29999999999999993 | entropy | True | 0.0484 | 0.0056 | 0.9928 | 0.9928 | 0.9928 | 0.9928 | 8.5607 | 39010.4000 | 0.0612 | 3.1495 |
| 6 | 8 | 1000 | 0 | 1 | 0.29999999999999993 | entropy | True | 0.0485 | 0.0057 | 0.9926 | 0.9926 | 0.9926 | 0.9926 | 8.5572 | 129698.8000 | 0.1335 | 12.3699 |
| 7 | 6 | 600 | 0 | 1 | 0.6 | entropy | True | 0.0516 | 0.0079 | 0.9908 | 0.9908 | 0.9909 | 0.9909 | 8.3287 | 73934.8000 | 0.0937 | 14.8545 |
| 8 | 9 | 1000 | 0 | 1 | 0.6 | entropy | True | 0.0517 | 0.0078 | 0.9908 | 0.9908 | 0.9909 | 0.9909 | 8.3252 | 123059.6000 | 0.1506 | 25.3281 |
| 9 | 3 | 300 | 0 | 1 | 0.6 | entropy | True | 0.0518 | 0.0082 | 0.9901 | 0.9901 | 0.9902 | 0.9902 | 8.3367 | 37002.4000 | 0.0570 | 6.5079 |

## Effect of each hyperparameter

### tree_count

![log_loss against tree_count](figures/effect-tree_count.png)

### feature_fraction

![log_loss against feature_fraction](figures/effect-feature_fraction.png)
