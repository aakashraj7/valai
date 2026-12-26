from pathlib import Path

import pytest

from valai.db import Store
from valai.ingest import import_complaints, import_lists

DATA = Path(__file__).resolve().parents[2] / "demo" / "data"


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)


@pytest.fixture
def loaded(store):
    import_lists(store, DATA)
    for batch, name in (("past", "past_complaints.csv"), ("today", "today_complaints.csv")):
        import_complaints(store, name, (DATA / name).read_bytes(), batch)
    return store


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    """Tests must give the same result whether or not a model is running."""
    monkeypatch.setenv("VALAI_AI", "0")
