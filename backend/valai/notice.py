"""Draft a Section 79(3)(b) notice. VALAI never sends it."""
import io
import json

from docx import Document

from . import browser, history
from .db import Store


def checks(store: Store, db, domain: str) -> list[dict]:
    """What must be true before a draft may move forward."""
    visit = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC LIMIT 1",
                       (domain,)).fetchone()
    review = db.execute("SELECT * FROM reviews WHERE subject=?", (domain,)).fetchone()
    intact = bool(visit and visit["folder"] and all(browser.verify(store, visit["id"]).values()))
    return [
        {"check": "Exact URL was live at the last check",
         "ok": bool(visit and visit["result"] == "Opened")},
        {"check": "Evidence is attached and unchanged", "ok": intact},
        {"check": "An officer verified the classification",
         "ok": bool(review and review["verdict"] in ("Accepted", "Changed"))},
    ]


def draft(store: Store, db, domain: str) -> bytes:
    missing = [c["check"] for c in checks(store, db, domain) if not c["ok"]]
    if missing:
        raise ValueError("Not ready: " + "; ".join(missing))
    visit = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC LIMIT 1",
                       (domain,)).fetchone()
    review = db.execute("SELECT * FROM reviews WHERE subject=?", (domain,)).fetchone()
    manifest = json.loads((store.evidence / visit["folder"] / "manifest.json").read_text("utf-8"))

    doc = Document()
    doc.add_heading("DRAFT - Notice under Section 79(3)(b), IT Act, 2000", 1)
    doc.add_paragraph("Sample template for a prototype. Not valid until checked and approved "
                      "by an authorised officer of DIG rank or above.")
    doc.add_paragraph("To: The Grievance Officer of the hosting provider / registrar of "
                      f"{domain}")
    doc.add_heading("Unlawful act", 2)
    doc.add_paragraph(f"Website type confirmed by the officer: {review['website_type'] or 'Fraud'}. "
                      f"Complaints received: "
                      f"{', '.join(c['number'] for c in history.complaints_for(db, 'domain', domain))}.")
    doc.add_heading("Legal basis", 2)
    doc.add_paragraph("[Officer to fill in the provisions that apply]")
    doc.add_heading("URL to be removed or disabled", 2)
    doc.add_paragraph(visit["url"])
    if visit["final_url"] != visit["url"]:
        doc.add_paragraph(f"Leads to: {visit['final_url']}")
    doc.add_heading("Evidence", 2)
    doc.add_paragraph(f"Captured on {visit['at']}")
    for payment in manifest["payments"]:
        doc.add_paragraph(f"Payment identifier shown: {payment['value']} ({payment['mode']})")
    for name, digest in manifest["hashes"].items():
        doc.add_paragraph(f"{name}  SHA-256: {digest}", style="List Bullet")
    doc.add_paragraph("\nApproved by: ______________    Date: ______________")
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
