"""Compare indicators with past complaints, police lists and genuine names."""
from difflib import SequenceMatcher

LOOKALIKE_RATIO = 0.85


def is_genuine(db, domain: str) -> bool:
    return db.execute("SELECT 1 FROM genuine_domains WHERE domain=?", (domain,)).fetchone() is not None


def listed(db, domain: str) -> list[dict]:
    return [dict(r) for r in db.execute("SELECT * FROM list_entries WHERE domain=?", (domain,))]


def complaints_for(db, kind: str, value: str) -> list[dict]:
    rows = db.execute(
        "SELECT DISTINCT c.id, c.number, c.date, c.category, c.amount, c.batch"
        " FROM identities i JOIN mentions m ON m.identity_id=i.id"
        " JOIN complaints c ON c.id=m.complaint_id"
        " WHERE i.kind=? AND i.value=? ORDER BY c.date", (kind, value))
    return [dict(r) for r in rows]


def lookalikes(db, domain: str) -> list[dict]:
    """Domains spelled almost the same. A warning only, never a link."""
    others = db.execute("SELECT value FROM identities WHERE kind='domain' AND value<>?"
                        " UNION SELECT domain FROM genuine_domains WHERE domain<>?",
                        (domain, domain))
    scored = ((r[0], SequenceMatcher(None, domain, r[0]).ratio()) for r in others)
    return sorted(({"domain": d, "similarity": round(s * 100)} for d, s in scored
                   if s >= LOOKALIKE_RATIO), key=lambda x: -x["similarity"])


def domain_status(db, domain: str) -> str:
    if is_genuine(db, domain):
        return "Whitelisted"
    if any(e["status"] == "Confirmed Blacklisted" for e in listed(db, domain)):
        return "Blacklisted"
    actioned = db.execute(
        "SELECT 1 FROM complaints c JOIN mentions m ON m.complaint_id=c.id"
        " JOIN identities i ON i.id=m.identity_id"
        " WHERE i.kind='domain' AND i.value=? AND c.verdict='Confirmed'", (domain,)).fetchone()
    if actioned:
        return "Previously Actioned"
    if any(c["batch"] == "past" for c in complaints_for(db, "domain", domain)):
        return "Previously Reported"
    if db.execute("SELECT 1 FROM visits WHERE domain=?", (domain,)).fetchone():
        return "Under Monitoring"
    return "New"
