"""SQLite storage. One file holds complaints, identities and the audit trail."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE,
    date TEXT, category TEXT, story TEXT, suspect TEXT,
    amount REAL NOT NULL DEFAULT 0,
    batch TEXT NOT NULL,                 -- 'past' or 'today'
    review_status TEXT NOT NULL DEFAULT 'Pending'
);
-- Victim details are kept apart from everything used for matching.
CREATE TABLE IF NOT EXISTS complainants (
    complaint_id INTEGER PRIMARY KEY REFERENCES complaints(id),
    name TEXT, mobile TEXT
);
CREATE TABLE IF NOT EXISTS identities (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL, value TEXT NOT NULL,
    UNIQUE (kind, value)
);
CREATE TABLE IF NOT EXISTS mentions (
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    identity_id INTEGER NOT NULL REFERENCES identities(id),
    found_in TEXT NOT NULL,
    PRIMARY KEY (complaint_id, identity_id, found_in)
);
-- What a complaint is about: read by the local model, or by rules without it.
CREATE TABLE IF NOT EXISTS insights (
    complaint_id INTEGER PRIMARY KEY REFERENCES complaints(id),
    type TEXT NOT NULL, names TEXT NOT NULL, channel TEXT NOT NULL, decided_by TEXT NOT NULL
);
-- Looking up one identity must not read every complaint.
CREATE INDEX IF NOT EXISTS mentions_identity ON mentions(identity_id);
CREATE TABLE IF NOT EXISTS list_entries (
    domain TEXT, source TEXT, listed_on TEXT, reason TEXT, status TEXT
);
CREATE TABLE IF NOT EXISTS genuine_domains (domain TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY,
    domain TEXT NOT NULL, url TEXT NOT NULL, final_url TEXT,
    at TEXT NOT NULL, result TEXT NOT NULL, title TEXT, text TEXT,
    payments TEXT, folder TEXT, changes TEXT
);
CREATE TABLE IF NOT EXISTS scores (
    domain TEXT PRIMARY KEY, detail TEXT NOT NULL
);
-- An officer's decision on a website (domain) or a complaint (number).
CREATE TABLE IF NOT EXISTS reviews (
    subject TEXT PRIMARY KEY, verdict TEXT NOT NULL, website_type TEXT,
    remarks TEXT, officer TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL, subject TEXT NOT NULL, action TEXT NOT NULL,
    reason TEXT NOT NULL, proof TEXT, decided_by TEXT NOT NULL,
    result TEXT, prev_hash TEXT NOT NULL, hash TEXT NOT NULL
);
"""

DEFAULT_HOME = Path(__file__).resolve().parents[2] / "var"


class Store:
    """Owns the data folder: the database and the evidence files."""

    def __init__(self, home: Path = DEFAULT_HOME):
        self.home = Path(home)
        self.evidence = self.home / "evidence"
        self.evidence.mkdir(parents=True, exist_ok=True)
        self.path = self.home / "valai.db"
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            yield db
            db.commit()
        finally:
            db.close()
