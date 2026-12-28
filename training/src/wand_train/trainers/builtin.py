"""The families that ``wand-train`` knows (``trainers/registry.py``).

Each real family adds its trainer here. The library registers the matching
classifier loaders itself.
"""

from __future__ import annotations

from wand_train.trainers.forest import ForestTrainer
from wand_train.trainers.logreg import LogregTrainer
from wand_train.trainers.mlp import MlpTrainer
from wand_train.trainers.registry import register_trainer
from wand_train.trainers.svm import SvmTrainer


def register_builtin_families() -> None:
    """Register the trainer of every real family."""
    register_trainer(MlpTrainer)
    register_trainer(SvmTrainer)
    register_trainer(LogregTrainer)
    register_trainer(ForestTrainer)
