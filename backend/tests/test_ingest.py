import pytest

from valai.ingest import import_complaints, read_rows

from conftest import DATA


def test_loading_twice_does_not_duplicate(loaded):
    again = import_complaints(loaded, "today_complaints.csv",
                              (DATA / "today_complaints.csv").read_bytes())
    assert again["added"] == 0 and again["already_loaded"] == 8


def test_victim_number_is_never_an_identity(loaded):
    with loaded.connect() as db:
        values = [r["value"] for r in db.execute("SELECT value FROM identities")]
    assert not any(v.startswith("+9198000000") for v in values)


def test_rejects_file_without_required_columns():
    with pytest.raises(ValueError):
        read_rows("x.csv", b"a,b\n1,2\n")
