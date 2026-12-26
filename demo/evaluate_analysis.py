"""Measure how well patterns, rules and the local model read complaints.

Reports identifiers found by the patterns, and complaint type and names from
the rules and, when a model is running, from the model.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "demo" / "data")]

from held_out_complaints import CASES as HELD_OUT  # noqa: E402
from test_complaints import CASES as DEVELOPMENT  # noqa: E402
from valai import ai, understand  # noqa: E402
from valai.extract import extract  # noqa: E402


def identifiers(CASES) -> None:
    right = found = expected = 0
    for _, story, wanted, _ in CASES:
        want = {tuple(w.split(":", 1)) for w in wanted.split(";") if w}
        got = {(k, v) for k, v in extract(story) if k not in ("url", "ifsc")}
        right, found, expected = right + len(want & got), found + len(got), expected + len(want)
        for miss in want - got:
            print("  missed:", miss)
        for extra in got - want:
            print("  extra:", extra)
    print(f"Identifiers: found {right} of {expected}; {right} of {found} reported were right")


def readings(label: str, read, CASES) -> None:
    correct = named = names_expected = names_given = 0
    started = time.time()
    for kind, story, _, name in CASES:
        answer = read(story)
        correct += answer["type"] == kind
        if name:
            names_expected += 1
            named += any(name.lower() in n.lower() or n.lower() in name.lower()
                         for n in answer["names"])
        names_given += len(answer["names"])
    print(f"{label}: type right {correct} of {len(CASES)}; names found {named} of "
          f"{names_expected} ({names_given} given); {(time.time() - started) / len(CASES):.1f}s each")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for title, cases in (("Development set (used to write the prompt)", DEVELOPMENT),
                         ("Held-out set", HELD_OUT)):
        print(f"\n{title}: {len(cases)} complaints")
        identifiers(cases)
        readings("Keyword rules", understand.by_rules, cases)
        if ai.backend():
            readings(f"Local AI ({ai.name()})", understand.read, cases)
