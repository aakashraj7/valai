"""The loop is tested with scripted planners that stand in for the model."""
import sys
from pathlib import Path

import pytest

from valai import agent, why

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "demo"))
import sites  # noqa: E402

PORT = 8797


@pytest.fixture(scope="module", autouse=True)
def dummy_sites():
    server = sites.start(PORT)
    yield
    server.shutdown()


def prefers(*words):
    """A stand-in model: picks the first option containing the earliest word."""
    def planner(case, options):
        for word in words:
            for number, text in enumerate(options):
                if word in text:
                    return {"choice": number, "reason": f"looking at {word}"}
        return {"choice": len(options) - 1, "reason": "done"}
    return planner


def actions(steps):
    return [s["action"] for s in steps]


def test_choices_change_the_path_and_new_clues_open_new_actions(loaded):
    steps = agent.investigate(loaded, "TN-2026-1001", PORT, prefers("Visit", "upi"))
    assert steps[0]["action"].startswith("Visit the website careerhub-jobs.test")
    # The UPI ID was not in the complaint: the agent found it on the site.
    assert "upi hr.recruit@okaxis" in steps[1]["action"]
    assert {s["decided_by"] for s in steps} == {"AI"}


def test_without_a_model_the_fixed_rules_take_over(loaded):
    steps = agent.investigate(loaded, "TN-2026-1001", PORT, lambda case, options: None)
    assert steps[0]["action"].startswith("Check the blacklists")
    assert {s["decided_by"] for s in steps} == {"Rule"}


def test_invented_choices_are_refused(loaded):
    steps = agent.investigate(loaded, "TN-2026-1005", PORT,
                              lambda case, options: {"choice": 99, "reason": "pay them"})
    assert {s["decided_by"] for s in steps} == {"Rule"}
    with loaded.connect() as db:
        assert "Refused the model's choice" in [a["action"] for a in why.trail(db, "TN-2026-1005")]


def test_the_model_cannot_stop_before_the_named_site_is_visited(loaded):
    steps = agent.investigate(loaded, "TN-2026-1001", PORT,
                              lambda case, options: {"choice": len(options) - 1, "reason": "safe"})
    assert any(a.startswith("Visit the website careerhub-jobs.test") for a in actions(steps))


def test_the_model_cannot_stop_while_a_phone_is_unsearched(loaded):
    steps = agent.investigate(loaded, "TN-2026-1001", PORT,
                              lambda case, options: {"choice": len(options) - 1, "reason": "done"})
    assert any("phone +919000011223" in a for a in actions(steps))


def test_a_complaint_with_no_clue_finishes_at_once(loaded):
    steps = agent.investigate(loaded, "TN-2026-1008", PORT, lambda case, options: None)
    assert [s["result"] for s in steps] == ["Finished"]
