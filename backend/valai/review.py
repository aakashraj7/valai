"""Officer decisions and the Today / Pending / Global lists."""
import json

from . import why

VERDICTS = ("Accepted", "Changed", "Rejected", "Needs further examination", "Benign")
CLOSED = ("Accepted", "Changed", "Rejected", "Benign")


def decide(db, subject: str, verdict: str, officer: str, website_type: str = "",
           remarks: str = "") -> None:
    if verdict not in VERDICTS:
        raise ValueError(f"Unknown verdict: {verdict}")
    if not officer.strip():
        raise ValueError("An officer name is required")
    db.execute("INSERT OR REPLACE INTO reviews VALUES (?,?,?,?,?,?)",
               (subject, verdict, website_type, remarks, officer, why.now()))
    status = "Completed" if verdict in CLOSED else "Pending"
    db.execute("UPDATE complaints SET review_status=? WHERE number=? OR id IN ("
               " SELECT m.complaint_id FROM mentions m JOIN identities i ON i.id=m.identity_id"
               " WHERE i.kind='domain' AND i.value=?)", (status, subject, subject))
    why.record(db, subject, f"Officer marked it {verdict}", remarks or "No remarks",
               "Officer review", officer)


def reopen(db, domain: str, reason: str) -> None:
    db.execute("DELETE FROM reviews WHERE subject=?", (domain,))
    db.execute("UPDATE complaints SET review_status='Pending' WHERE id IN ("
               " SELECT m.complaint_id FROM mentions m JOIN identities i ON i.id=m.identity_id"
               " WHERE i.kind='domain' AND i.value=?)", (domain,))
    why.record(db, domain, "Sent back for review", reason, "Monitoring")


def queue(db, section: str) -> list[dict]:
    where = {"today": "batch='today'",
             "pending": "batch='past' AND review_status='Pending'",
             "global": "1=1"}[section]
    rows = db.execute("SELECT id, number, date, category, amount, story, review_status"
                      f" FROM complaints WHERE {where} ORDER BY date DESC, number")
    result = []
    for row in rows:
        clues = db.execute("SELECT DISTINCT i.kind, i.value FROM mentions m JOIN identities i"
                           " ON i.id=m.identity_id WHERE m.complaint_id=?", (row["id"],))
        insight = db.execute("SELECT type, names, channel, decided_by FROM insights"
                             " WHERE complaint_id=?", (row["id"],)).fetchone()
        result.append({**dict(row), "clues": [dict(c) for c in clues],
                       "insight": insight and {**dict(insight),
                                               "names": json.loads(insight["names"])}})
    return result
