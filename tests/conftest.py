from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data"


@pytest.fixture
def list_file() -> Path:
    return DATA / "list_units.txt"


@pytest.fixture
def show_file() -> Path:
    return DATA / "show.txt"


@pytest.fixture
def notfound_list_file() -> Path:
    return DATA / "notfound_list.txt"


@pytest.fixture
def notfound_show_file() -> Path:
    return DATA / "notfound_show.txt"
