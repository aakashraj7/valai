"""The "Why?" trail: every action records its reason before it runs.

Entries form a hash chain, so a later edit to any of them can be detected.
"""
import hashlib
import json
from datetime import datetime, timezone

FIELDS = ("at", "subject", "action", "reason", "proof", "decided_by")


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _digest(previous: str, entry: dict) -> str:
    body = json.dumps({k: entry[k] for k in FIELDS}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256((previous + body).encode()).hexdigest()


def record(db, subject: str, action: str, reason: str, proof: str = "",
           decided_by: str = "Rule") -> int:
    last = db.execute("SELECT hash FROM actions ORDER BY id DESC LIMIT 1").fetchone()
    previous = last["hash"] if last else ""
    entry = {"at": now(), "subject": subject, "action": action, "reason": reason,
             "proof": proof, "decided_by": decided_by}
    cursor = db.execute(
        "INSERT INTO actions(at, subject, action, reason, proof, decided_by, prev_hash, hash)"
        " VALUES (:at,:subject,:action,:reason,:proof,:decided_by,:prev,:hash)",
        {**entry, "prev": previous, "hash": _digest(previous, entry)})
    return cursor.lastrowid


def finish(db, action_id: int, result: str) -> None:
    db.execute("UPDATE actions SET result=? WHERE id=?", (result, action_id))


def trail(db, subject: str) -> list[dict]:
    rows = db.execute("SELECT id, at, action, reason, proof, decided_by, result"
                      " FROM actions WHERE subject=? ORDER BY id", (subject,))
    return [dict(r) for r in rows]


def verify_chain(db) -> int | None:
    """Return the id of the first altered entry, or None when all are intact."""
    previous = ""
    for row in db.execute("SELECT * FROM actions ORDER BY id"):
        if row["prev_hash"] != previous or row["hash"] != _digest(previous, row):
            return row["id"]
        previous = row["hash"]
    return None
