from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]


@pytest.fixture
def repository_config() -> Path:
    """The real ``config/`` folder of the repository."""
    return REPOSITORY / "config"
