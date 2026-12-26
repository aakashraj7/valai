import sys
from pathlib import Path

import httpx
import pytest

from valai import export, linking, notice, pipeline, review

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "demo"))
import sites  # noqa: E402

PORT = 8798


@pytest.fixture(scope="module", autouse=True)
def dummy_sites():
    server = sites.start(PORT)
    yield
    server.shutdown()


def test_full_story(loaded, monkeypatch):
    monkeypatch.setenv("VALAI_AI", "0")
    pipeline.analyse(loaded, PORT)
    with loaded.connect() as db:
        case = linking.build(db)["cases"][0]
        assert case["sites"] == ["careerhub-jobs.test", "easywork-apply.test", "tn-jobportal.test"]
        assert "TN-2026-0107" in [lead["number"] for lead in case["leads"]]
        with pytest.raises(ValueError):
            notice.draft(loaded, db, "careerhub-jobs.test")
        review.decide(db, "careerhub-jobs.test", "Accepted", "Demo Officer", "Fake job website")
        assert notice.draft(loaded, db, "careerhub-jobs.test")[:2] == b"PK"
        assert notice.draft_pdf(loaded, db, "careerhub-jobs.test")[:4] == b"%PDF"
        assert export.workbook(db)[:2] == b"PK"

    httpx.post(f"http://127.0.0.1:{PORT}/_admin/upi/careerhub-jobs.test",
               content="new.collect@ybl", trust_env=False)
    changes = pipeline.recheck(loaded, "careerhub-jobs.test", PORT)["changes"]
    assert "new.collect@ybl" in changes[0]
    with loaded.connect() as db:
        assert not db.execute("SELECT 1 FROM reviews").fetchone()


def test_spreadsheet_formulas_are_neutralised():
    assert export.safe("=HYPERLINK(1)").startswith("'")
