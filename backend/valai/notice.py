"""Draft a Section 79(3)(b) notice. VALAI never sends it."""
import html
import io
import json

from docx import Document
from playwright.sync_api import sync_playwright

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


def content(store: Store, db, domain: str) -> list[tuple[str, str]]:
    """The notice as (style, text) blocks, so Word and PDF say the same thing."""
    missing = [c["check"] for c in checks(store, db, domain) if not c["ok"]]
    if missing:
        raise ValueError("Not ready: " + "; ".join(missing))
    visit = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC LIMIT 1",
                       (domain,)).fetchone()
    review = db.execute("SELECT * FROM reviews WHERE subject=?", (domain,)).fetchone()
    manifest = json.loads((store.evidence / visit["folder"] / "manifest.json").read_text("utf-8"))
    complaints = ", ".join(c["number"] for c in history.complaints_for(db, "domain", domain))
    blocks = [
        ("title", "DRAFT - Notice under Section 79(3)(b), IT Act, 2000"),
        ("text", "Sample template for a prototype. Not valid until checked and approved "
                 "by an authorised officer of DIG rank or above."),
        ("text", f"To: The Grievance Officer of the hosting provider / registrar of {domain}"),
        ("heading", "Unlawful act"),
        ("text", f"Website type confirmed by the officer: {review['website_type'] or 'Fraud'}. "
                 f"Complaints received: {complaints}."),
        ("heading", "Legal basis"),
        ("text", "[Officer to fill in the provisions that apply]"),
        ("heading", "URL to be removed or disabled"),
        ("text", visit["url"]),
    ]
    if visit["final_url"] != visit["url"]:
        blocks.append(("text", f"Leads to: {visit['final_url']}"))
    blocks += [("heading", "Evidence"), ("text", f"Captured on {visit['at']}")]
    blocks += [("text", f"Payment identifier shown: {p['value']} ({p['mode']})")
               for p in manifest["payments"]]
    blocks += [("bullet", f"{name}  SHA-256: {digest}")
               for name, digest in manifest["hashes"].items()]
    blocks.append(("text", "Approved by: ______________    Date: ______________"))
    return blocks


def draft(store: Store, db, domain: str) -> bytes:
    """The draft as a Word file."""
    doc = Document()
    for style, text in content(store, db, domain):
        if style in ("title", "heading"):
            doc.add_heading(text, 1 if style == "title" else 2)
        else:
            doc.add_paragraph(text, style="List Bullet" if style == "bullet" else None)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def draft_pdf(store: Store, db, domain: str) -> bytes:
    """The same draft as a PDF, printed by the browser that is already installed."""
    tags = {"title": "h1", "heading": "h2", "text": "p", "bullet": "li"}
    body = "".join(f"<{tags[s]}>{html.escape(t)}</{tags[s]}>"
                   for s, t in content(store, db, domain))
    page = ("<meta charset='utf-8'><style>body{font:11pt sans-serif}h1{font-size:15pt}"
            "h2{font-size:12pt}li{font-size:9pt;word-break:break-all}</style>" + body)
    with sync_playwright() as play:
        chrome = play.chromium.launch()
        try:
            tab = chrome.new_page(java_script_enabled=False)
            tab.route("**/*", lambda route: route.abort())   # nothing is fetched
            tab.set_content(page)
            return tab.pdf(format="A4", margin={"top": "2cm", "bottom": "2cm",
                                                "left": "2cm", "right": "2cm"})
        finally:
            chrome.close()
