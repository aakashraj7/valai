"""Load complaint files (CSV or XLSX) and police lists into the store."""
import csv
import io
from pathlib import Path

from openpyxl import load_workbook

from .db import Store
from .extract import extract, normalise_phone

# Accepted spellings of each column, so a slightly different export still loads.
COLUMNS = {
    "number": ("acknowledgement no", "complaint id", "ack no"),
    "date": ("complaint date", "date"),
    "category": ("category", "crime type"),
    "name": ("victim name", "complainant name"),
    "mobile": ("victim mobile", "complainant mobile"),
    "story": ("crime additional information", "additional information"),
    "suspect": ("suspect details",),
    "amount": ("amount lost", "amount"),
}


def read_rows(filename: str, data: bytes) -> list[dict]:
    """Read every cell as text so long account numbers are not damaged."""
    if filename.lower().endswith(".xlsx"):
        sheet = load_workbook(io.BytesIO(data), read_only=True).active
        table = [["" if c is None else str(c) for c in r]
                 for r in sheet.iter_rows(values_only=True)]
    elif filename.lower().endswith(".csv"):
        table = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    else:
        raise ValueError("Only CSV and XLSX files are accepted")
    if not table:
        raise ValueError("The file is empty")
    header = [h.strip().lower() for h in table[0]]
    index = {key: next((header.index(n) for n in names if n in header), None)
             for key, names in COLUMNS.items()}
    missing = [k for k in ("number", "story") if index[k] is None]
    if missing:
        raise ValueError(f"Missing column(s): {', '.join(missing)}")
    return [{k: (r[i].strip() if i is not None and i < len(r) else "")
             for k, i in index.items()} for r in table[1:] if any(r)]


def _amount(text: str) -> float:
    try:
        return float(text.replace(",", "") or 0)
    except ValueError:
        return 0.0


def add_identity(db, kind: str, value: str) -> int:
    db.execute("INSERT OR IGNORE INTO identities(kind, value) VALUES (?, ?)", (kind, value))
    return db.execute("SELECT id FROM identities WHERE kind=? AND value=?",
                      (kind, value)).fetchone()["id"]


def import_complaints(store: Store, filename: str, data: bytes, batch: str = "today") -> dict:
    added = skipped = clues = 0
    broken = []
    rows = read_rows(filename, data)
    with store.connect() as db:
        for line, row in enumerate(rows, start=2):
            if not row["number"]:
                broken.append({"line": line, "reason": "No complaint number"})
                continue
            cursor = db.execute(
                "INSERT OR IGNORE INTO complaints"
                "(number, date, category, story, suspect, amount, batch) VALUES (?,?,?,?,?,?,?)",
                (row["number"], row["date"], row["category"] or "Unclassified",
                 row["story"], row["suspect"], _amount(row["amount"]), batch))
            if not cursor.rowcount:
                skipped += 1
                continue
            added += 1
            complaint_id = cursor.lastrowid
            db.execute("INSERT INTO complainants VALUES (?,?,?)",
                       (complaint_id, row["name"], row["mobile"]))
            own = normalise_phone(row["mobile"]) if row["mobile"] else None
            for found_in in ("story", "suspect"):
                for kind, value in extract(row[found_in]):
                    # The victim's own number must never link cases.
                    if kind == "phone" and value == own:
                        continue
                    db.execute("INSERT OR IGNORE INTO mentions VALUES (?,?,?)",
                               (complaint_id, add_identity(db, kind, value), found_in))
                    clues += 1
    return {"added": added, "already_loaded": skipped, "clues": clues, "needs_fixing": broken}


def import_lists(store: Store, data_dir: Path) -> None:
    with store.connect() as db:
        db.execute("DELETE FROM list_entries")
        db.execute("DELETE FROM genuine_domains")
        with open(data_dir / "blacklist.csv", encoding="utf-8") as handle:
            db.executemany(
                "INSERT INTO list_entries VALUES "
                "(:domain, :source, :listed_on, :reason, :status)", csv.DictReader(handle))
        with open(data_dir / "genuine_domains.csv", encoding="utf-8") as handle:
            db.executemany("INSERT INTO genuine_domains VALUES (:domain)", csv.DictReader(handle))
