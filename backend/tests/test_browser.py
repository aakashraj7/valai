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


def test_agent_closes_the_popup_and_picks_among_several_actions(store, monkeypatch):
    monkeypatch.setenv("VALAI_AI", "0")
    browser.visit(store, "http://careerhub-jobs.test/", PORT)
    with store.connect() as db:
        done = [r[0] for r in db.execute("SELECT action FROM actions ORDER BY id")]
    assert done[1:4] == ["Clicked 'Close'", "Clicked 'Apply Now'", "Opened 'Pay Fee'"]


def test_model_can_wander_and_recover(store, monkeypatch):
    """A scripted stand-in: blocked click, close, dead end, back, then on."""
    wanted = ["Apply Now", "Close", "About us", "Go back", "Close",
              "Apply Now", "Pay Fee"]

    def stand_in(instruction, evidence, schema):
        want = wanted.pop(0)
        line = next(l for l in evidence.splitlines() if l.startswith("[") and want in l)
        return {"choice": int(line[1:line.index("]")]), "reason": "scripted"}

    monkeypatch.setattr(browser.ai, "ask", stand_in)
    seen = browser.visit(store, "http://careerhub-jobs.test/", PORT)
    assert seen["final_url"].endswith("/pay") and seen["payments"]


def test_form_buttons_are_never_offered():
    assert "e.closest('form')" in browser.ELEMENTS


def test_outside_addresses_are_refused(store):
    with pytest.raises(ValueError):
        browser.visit(store, "http://example.com/", PORT)
