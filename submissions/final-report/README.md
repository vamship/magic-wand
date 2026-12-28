# Final Report

> **Version** 8 | **Updated** 2026-12-27 | **Final**

## Overview

This folder holds the source of the final report: `main.tex` and its
figures. It says how to rebuild the figures and compile the report.

## Contents

| Path | Content |
|---|---|
| `magic-wand-report.pdf` | The report as submitted, compiled on Overleaf |
| `main.tex` | The report |
| `figures/` | Every figure, PDF (and PNG copies for a quick look). The `arch-*` diagrams are redrawn from `docs/architecture.md` |
| `make_figures.py` | Makes every file in `figures/` from the repository |

## Steps

1. Figures, from the repository root. They read `training-data/`, the
   stored searches in `reports/<family>/exploration/`, the training run
   of each model in `reports/<family>/training/`, and the settings of the
   one session that the pipeline figure replays, in `data/`. The MLP runs
   are Vamshi's (seed 7536), copied from his repository; the others use
   seed 42:

   ```text
   uv run python submissions/final-report/make_figures.py
   ```

2. Upload `main.tex` and `figures/*.pdf` to Overleaf, keeping the
   `figures/` folder, and compile with pdfLaTeX.
