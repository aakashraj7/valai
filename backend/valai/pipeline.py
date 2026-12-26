"""Run the whole analysis for the websites named in today's complaints."""
import json

from . import browser, history, review, scoring, why
from .db import Store


def websites(db) -> list[tuple[str, str]]:
    """(domain, url) for each suspicious website in today's complaints."""
    rows = db.execute(
        "SELECT DISTINCT i.value FROM identities i JOIN mentions m ON m.identity_id=i.id"
        " JOIN complaints c ON c.id=m.complaint_id WHERE i.kind='domain' AND c.batch='today'"
        " ORDER BY i.value").fetchall()
    result = []
    for row in rows:
        domain = row["value"]
        if history.is_genuine(db, domain):
            continue
        urls = [r[0] for r in db.execute("SELECT value FROM identities WHERE kind='url'")
                if browser.domain_of(r[0]) == domain]
        result.append((domain, min(urls, key=len) if urls else f"http://{domain}/"))
    return result


def investigate(store: Store, domain: str, url: str, port: int = browser.DEMO_PORT) -> dict:
    with store.connect() as db:
        status = history.domain_status(db, domain)
        step = why.record(db, domain, "Checked past complaints and blacklists",
                          "Every website is compared with what police already know")
        why.finish(db, step, status)
    if browser.allowed(url):
        browser.visit(store, url, port)
    with store.connect() as db:
        return scoring.score(db, domain)


def analyse(store: Store, port: int = browser.DEMO_PORT) -> list[dict]:
    with store.connect() as db:
        sites = websites(db)
    for domain, url in sites:
        investigate(store, domain, url, port)
    with store.connect() as db:   # score again now that every site has been seen
        return [scoring.score(db, domain) for domain, _ in sites]


def recheck(store: Store, domain: str, port: int = browser.DEMO_PORT) -> dict:
    """Visit again and report important differences from the last copy."""
    with store.connect() as db:
        before = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC", (domain,)).fetchone()
    if not before:
        raise ValueError("This website has not been checked yet")
    visit = browser.visit(store, before["url"], port)
    old = {p["value"] for p in json.loads(before["payments"] or "[]")}
    new = {p["value"] for p in visit["payments"]}
    changes = []
    if old != new:
        changes.append(f"Payment identifier changed from {', '.join(sorted(old)) or 'none'} "
                       f"to {', '.join(sorted(new)) or 'none'}")
    if before["result"] != visit["result"]:
        changes.append(f"Availability changed: {before['result']} to {visit['result']}")
    with store.connect() as db:
        db.execute("UPDATE visits SET changes=? WHERE id=?", (json.dumps(changes), visit["id"]))
        if changes:
            review.reopen(db, domain, "; ".join(changes))
        scoring.score(db, domain)
    return {"domain": domain, "changes": changes}
