import sys
from pathlib import Path

import pytest

from valai import browser

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "demo"))
import sites  # noqa: E402

PORT = 8799


@pytest.fixture(scope="module", autouse=True)
def dummy_sites():
    server = sites.start(PORT)
    yield
    server.shutdown()


def test_agent_reaches_the_qr_code_and_detects_tampering(store, monkeypatch):
    monkeypatch.setenv("VALAI_AI", "0")
    seen = browser.visit(store, "http://careerhub-jobs.test/", PORT)
    assert seen["payments"][0]["value"] == "hr.recruit@okaxis"
    assert seen["final_url"].endswith("/pay")
    assert all(browser.verify(store, seen["id"]).values())
    (store.evidence / f"visit-{seen['id']}" / "step-1.png").write_bytes(b"changed")
    assert browser.verify(store, seen["id"])["step-1.png"] is False


def test_outside_addresses_are_refused(store):
    with pytest.raises(ValueError):
        browser.visit(store, "http://example.com/", PORT)
