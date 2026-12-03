from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data"


@pytest.fixture
def list_file() -> Path:
    return DATA / "list_units.txt"


@pytest.fixture
def show_file() -> Path:
    return DATA / "show.txt"
