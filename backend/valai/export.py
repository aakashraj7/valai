"""One consolidated record per website, as an Excel file."""
import io
import json

from openpyxl import Workbook
from openpyxl.styles import Font

from . import history

COLUMNS = ["Complaint IDs", "URL", "Final URL", "Domain", "Website Type", "Domain Status",
           "Blacklist Source", "Payment Mode", "Payment Identifier", "Payment Risk %",
           "Red Flags", "Red-Flag %", "Risk Level", "Confidence %", "Human Verification",
           "Reviewer Remarks", "Action Recommended", "Captured At"]
ACTIONS = {"Critical": "Notice", "High": "Notice", "Medium": "Verify", "Low": "Monitor"}


def safe(value):
    """Stop text from a complaint or website running as a spreadsheet formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def records(db) -> list[list]:
    rows = []
    for stored in db.execute("SELECT * FROM scores ORDER BY domain").fetchall():
        data, domain = json.loads(stored["detail"]), stored["domain"]
        visit = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC", (domain,)).fetchone()
        review = db.execute("SELECT * FROM reviews WHERE subject=?", (domain,)).fetchone()
        payments = json.loads(visit["payments"] or "[]") if visit else []
        web = data["website"]
        rows.append([
            ", ".join(c["number"] for c in history.complaints_for(db, "domain", domain)),
            visit["url"] if visit else "", visit["final_url"] if visit else "", domain,
            data["type"], history.domain_status(db, domain),
            ", ".join(e["source"] for e in history.listed(db, domain)),
            ", ".join(p["mode"] for p in payments), ", ".join(p["value"] for p in payments),
            data["payment"]["percent"], web["flags"], web["percent"], web["level"],
            web["confidence"], review["verdict"] if review else "Pending",
            review["remarks"] if review else "", ACTIONS.get(web["level"], "Verify"),
            visit["at"] if visit else ""])
    return rows


def workbook(db) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Websites"
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in records(db):
        sheet.append([safe(v) for v in row])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
