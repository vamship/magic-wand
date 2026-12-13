# MLP selection protocol (strategy A, random split)

> **Version** 1 | **Updated** 2026-12-13 | **Draft**

An earlier round of runs used five seeds and is discarded: its test sets
overlapped, so selecting across seeds leaked test data. Nothing in this
protocol uses those runs.

**Seed:** 7536, drawn at random on 2026-12-13 and used for every step.

**Metric:** mean cross-validation log loss, lowest wins.

1. Run `mlp-coarse` (5-fold, `maxEpochs` 400) with the seed.
2. Take the top 5 candidates and write them down.
3. Edit `mlp-fine` into a grid around them, then run it with the same seed.
4. Take the candidate with the lowest fine log loss. There is no tie-break.
5. Train it on the full training set and score the test set once. This is
   the only time the test set is read.
6. No retuning after the test, whatever the result.

## Record

Coarse run `20261213-101119-mlp-coarse`, seed 7536. Top 5 by mean log loss:
candidates 4, 5, 7, 14 and 1 (0.0140, 0.0144, 0.0163, 0.0164, 0.0164).

They use 1 or 2 layers, 64, 128 or 256 units, and learning rate 0.0001 or
0.001. The fine grid is those values crossed with dropout 0.1 and 0.3 and
weight decay 0.0001 and 0.001: 2 x 3 x 2 x 2 x 2 = 48 candidates.

Fine run `20261213-101734-mlp-fine`, seed 7536. Winner: candidate 9 (1 layer,
128 units, learning rate 0.0001, dropout 0.1, weight decay 0.0001), mean log
loss 0.0140.

Final model `mlp-20261213-102720`, trained on the full training set and
scored on the test set once: accuracy 0.9944, macro-F1 0.9944, log loss
0.0177.
