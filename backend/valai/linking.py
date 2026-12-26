"""Group websites into linked cases.

A link needs at least two independent clues, one of them strong. One shared
clue is only reported as a lead for the officer to check.
"""
import json
import re
from difflib import SequenceMatcher
from itertools import combinations

from . import history
from .extract import extract

STRONG = {"upi", "account", "phone"}
LABELS = {"upi": "UPI ID", "account": "Bank account", "phone": "Phone number",
          "design": "Almost the same page wording"}


def clues_of(db, domain: str) -> tuple[set[tuple[str, str]], str]:
    """Clues seen on the site or named beside it in complaints, and page text."""
    clues, text = set(), ""
    visit = db.execute("SELECT text, payments FROM visits WHERE domain=? AND result='Opened'"
                       " ORDER BY id DESC LIMIT 1", (domain,)).fetchone()
    if visit:
        text = visit["text"] or ""
        clues |= {(k, v) for k, v in extract(text) if k in STRONG}
        clues |= {("upi" if "@" in p["value"] else "account", p["value"])
                  for p in json.loads(visit["payments"] or "[]")}
    for complaint in history.complaints_for(db, "domain", domain):
        rows = db.execute("SELECT i.kind, i.value FROM mentions m JOIN identities i"
                          " ON i.id=m.identity_id WHERE m.complaint_id=?", (complaint["id"],))
        clues |= {(r["kind"], r["value"]) for r in rows if r["kind"] in STRONG}
    return clues, text


def independent(shared: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """A UPI ID built from a phone number is the same fact, so count it once."""
    phones = {v[-10:] for k, v in shared if k == "phone"}
    return {(k, v) for k, v in shared
            if not (k == "upi" and re.sub(r"\D", "", v.split("@")[0])[-10:] in phones)}


def compare(first, second) -> dict:
    (clues_a, text_a), (clues_b, text_b) = first, second
    reasons = [{"kind": k, "label": LABELS[k], "value": v, "strong": True}
               for k, v in sorted(independent(clues_a & clues_b))]
    if text_a and text_b and SequenceMatcher(None, text_a, text_b, autojunk=False).ratio() > 0.85:
        reasons.append({"kind": "design", "label": LABELS["design"], "value": "", "strong": False})
    return {"reasons": reasons,
            "linked": len(reasons) >= 2 and any(r["strong"] for r in reasons)}


def _complaints(db, domains) -> list[dict]:
    seen = {c["id"]: c for d in domains for c in history.complaints_for(db, "domain", d)}
    return sorted(seen.values(), key=lambda c: c["date"])


def build(db) -> dict:
    domains = [r[0] for r in db.execute("SELECT DISTINCT domain FROM visits ORDER BY domain")]
    data = {d: clues_of(db, d) for d in domains}
    pairs = {(a, b): compare(data[a], data[b]) for a, b in combinations(domains, 2)}
    group = {d: d for d in domains}

    def root(d):
        while group[d] != d:
            d = group[d]
        return d

    for (a, b), result in pairs.items():
        if result["linked"]:
            group[root(b)] = root(a)
    members: dict[str, list[str]] = {}
    for d in domains:
        members.setdefault(root(d), []).append(d)

    cases = []
    for sites in (m for m in members.values() if len(m) > 1):
        complaints = _complaints(db, sites)
        ids = {c["id"] for c in complaints}
        clues = set().union(*(data[s][0] for s in sites))
        leads = {}
        for kind, value in clues:
            for c in history.complaints_for(db, kind, value):
                if c["id"] not in ids:
                    leads[c["number"]] = {**c, "shared": f"{LABELS[kind]} {value}"}
        cases.append({
            "sites": sites, "complaints": complaints,
            "money_lost": sum(c["amount"] for c in complaints),
            "links": [{"a": a, "b": b, **r} for (a, b), r in pairs.items()
                      if r["linked"] and a in sites and b in sites],
            "leads": list(leads.values())})
    cases.sort(key=lambda c: (-len(c["complaints"]), -c["money_lost"]))
    not_linked = [{"a": a, "b": b, "reasons": r["reasons"],
                   "why": "Only one kind of weak or single clue matches"}
                  for (a, b), r in pairs.items() if r["reasons"] and not r["linked"]]
    return {"cases": cases, "not_linked": not_linked}
