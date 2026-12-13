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
