"""Rule-based risk score. Code calculates it; a model never does.

Risk % = points of signs found / points of signs that could be checked.
A sign that could not be checked is left out and shown as such.
"""
import json
import re

from . import history, why

LEVELS = ((70, "Critical"), (40, "High"), (20, "Medium"), (0, "Low"))
PERSONAL_HANDLES = ("@okaxis", "@okhdfc", "@okicici", "@oksbi", "@ybl", "@ibl", "@paytm")
BRANDS = r"\b(sbi|state bank|rbi|income tax|government|police|kyc)\b"
TYPES = (("Fake job/recruitment website", r"\b(job|resume|work.from.home|recruit)"),
         ("Fake loan website", r"\bloan"),
         ("Fake investment/trading website", r"\b(invest|double|returns|trading)"),
         ("Fake banking/financial website", r"\b(bank|kyc|net banking)"),
         ("Fake e-commerce/shopping website", r"\b(shop|cart|order|delivery)"))


def website_type(text: str) -> str:
    counts = [(len(re.findall(pattern, text, re.I)), name) for name, pattern in TYPES]
    best, name = max(counts, key=lambda c: c[0])
    return name if best else "Suspicious website - category undetermined"


def _sign(group, name, points, found, proof=""):
    """found: True, False, or None when it could not be checked."""
    return {"group": group, "name": name, "points": points, "found": found, "proof": proof}


def signs_for(db, domain: str) -> list[dict]:
    visit = db.execute("SELECT * FROM visits WHERE domain=? ORDER BY id DESC LIMIT 1",
                       (domain,)).fetchone()
    opened = bool(visit and visit["result"] == "Opened")
    text = (visit["text"] or "") if opened else ""
    payments = json.loads(visit["payments"] or "[]") if opened else []
    upis = [p["value"] for p in payments if "@" in p["value"]]
    complaints = history.complaints_for(db, "domain", domain)

    def page(pattern):
        return bool(re.search(pattern, text, re.I)) if opened else None

    listed = history.listed(db, domain)
    alike = history.lookalikes(db, domain)
    clues = upis + [r["value"] for r in db.execute(
        "SELECT DISTINCT i.value FROM mentions m JOIN identities i ON i.id=m.identity_id"
        " WHERE i.kind='phone' AND m.complaint_id IN (SELECT m2.complaint_id FROM mentions m2"
        " JOIN identities d ON d.id=m2.identity_id WHERE d.kind='domain' AND d.value=?)", (domain,))]
    mine = {c["id"] for c in complaints}
    repeated = [c["number"] for v in clues
                for c in history.complaints_for(db, "upi" if "@" in v else "phone", v)
                if c["id"] not in mine]
    return [
        _sign("Domain", "Name looks like another known name", 10, bool(alike),
              ", ".join(a["domain"] for a in alike)),
        _sign("Domain", "Found on a blacklist", 10, bool(listed),
              ", ".join(e["source"] for e in listed)),
        _sign("Domain", "Domain created in the last 30 days", 5, None),
        _sign("Domain", "Shares a server with known scam sites", 5, None),
        _sign("Content", "Claims to be a bank or government body", 10, page(BRANDS)),
        _sign("Content", "Asks for an OTP or password", 10, page(r"\b(otp|password)\b")),
        _sign("Content", "Unrealistic offer", 5,
              page(r"guaranteed|no experience|double|earn rs ?[\d,]{5,}")),
        _sign("Content", "Pressure to pay now", 5, page(r"pay .{0,20}now|closes today|hurry")),
        _sign("Payment", "Personal UPI ID used by a 'company'", 10,
              any(u.endswith(PERSONAL_HANDLES) for u in upis) if opened else None, ", ".join(upis)),
        _sign("Payment", "Only crypto or gift cards accepted", 10, page(r"bitcoin|usdt|gift card")),
        _sign("Payment", "Several different UPI IDs", 5, len(set(upis)) > 1 if opened else None),
        _sign("History", "UPI ID or phone seen in other complaints", 10, bool(repeated),
              ", ".join(sorted(set(repeated)))),
        _sign("History", "Website named in an earlier complaint", 10,
              any(c["batch"] == "past" for c in complaints)),
    ]


def level_for(percent: int) -> str:
    return next(name for floor, name in LEVELS if percent >= floor)


def calculate(signs: list[dict], confirmed_listing: bool = False) -> dict:
    checked = [s for s in signs if s["found"] is not None]
    total = sum(s["points"] for s in checked)
    found = sum(s["points"] for s in checked if s["found"])
    if not total:
        return {"percent": None, "level": "Not enough information", "confidence": 0,
                "found": 0, "checked": 0, "flags": 0, "note": ""}
    percent = round(100 * found / total)
    level, note = level_for(percent), ""
    serious = sum(1 for s in checked if s["found"] and s["points"] == 10)
    if (serious >= 2 or confirmed_listing) and level in ("Low", "Medium"):
        level = "High"
        note = ("Raised to High: confirmed blacklist match" if confirmed_listing
                else f"Raised to High: {serious} serious signs found")
    return {"percent": percent, "level": level, "found": found, "checked": total,
            "confidence": round(100 * total / sum(s["points"] for s in signs)),
            "flags": sum(1 for s in checked if s["found"]), "note": note}


def score(db, domain: str) -> dict:
    signs = signs_for(db, domain)
    confirmed = any(e["status"] == "Confirmed Blacklisted" for e in history.listed(db, domain))
    visit = db.execute("SELECT text FROM visits WHERE domain=? ORDER BY id DESC", (domain,)).fetchone()
    stories = " ".join(c["story"] for c in db.execute(
        "SELECT story FROM complaints WHERE id IN (SELECT complaint_id FROM mentions m JOIN"
        " identities i ON i.id=m.identity_id WHERE i.kind='domain' AND i.value=?)", (domain,)))
    result = {
        "domain": domain, "signs": signs,
        "website": calculate(signs, confirmed),
        "payment": calculate([s for s in signs if s["group"] == "Payment"]),
        "type": website_type(f"{(visit['text'] if visit else '') or ''} {stories}"),
    }
    db.execute("INSERT OR REPLACE INTO scores VALUES (?,?)", (domain, json.dumps(result)))
    found = [s["name"] for s in signs if s["found"]]
    step = why.record(db, domain, "Calculated the risk score",
                      "; ".join(found) or "No warning sign was found", "Fixed scoring rules")
    web = result["website"]
    why.finish(db, step, f"{web['level']} ({web['percent']}%) {web['note']}".strip())
    return result
