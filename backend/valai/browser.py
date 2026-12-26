"""Visit a suspicious site, follow it to the payment page and keep evidence.

The agent can only open links. It never types, submits forms or downloads.
"""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

from . import ai, why
from .db import Store
from .extract import domain_of, extract

MAX_STEPS = 5
DEMO_PORT = 8765
ALLOWED_SUFFIX = ".test"   # the prototype opens only the local dummy sites
PAYMENT_WORDS = ("pay", "fee", "deposit", "checkout", "apply", "register")


def allowed(url: str) -> bool:
    return domain_of(url).endswith(ALLOWED_SUFFIX) or url.startswith("data:")


def guard(route):
    request = route.request
    form_submit = request.method != "GET"
    if form_submit or not allowed(request.url):
        route.abort("blockedbyclient")
    else:
        route.continue_()


def read_qr(png: bytes) -> str:
    image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(image)
    return text


def payments_from(qr: str, text: str) -> list[dict]:
    found = []
    if qr.startswith("upi://"):
        query = parse_qs(urlsplit(qr).query)
        found.append({"mode": "UPI QR", "value": query.get("pa", [""])[0].lower(),
                      "name": query.get("pn", [""])[0], "amount": query.get("am", [""])[0]})
    for kind, value in extract(text):
        if kind in ("upi", "account") and value not in [p["value"] for p in found]:
            found.append({"mode": "UPI" if kind == "upi" else "Bank account",
                          "value": value, "name": "", "amount": ""})
    return found


def choose_link(links: list[dict], visited: set[str]) -> tuple[dict | None, str, str]:
    """Pick the next link. Returns (link, reason, decided_by)."""
    open_links = [l for l in links if l["href"] not in visited and allowed(l["href"])]
    if not open_links:
        return None, "No unvisited link is left", "Rule"
    answer = ai.ask(
        "You investigate a suspected scam site. Choose the link most likely to lead "
        "to payment details.",
        "\n".join(f"[{n}] {l['text']}" for n, l in enumerate(open_links)),
        {"type": "object", "properties": {"element": {"type": "integer"},
                                          "reason": {"type": "string"}},
         "required": ["element", "reason"]})
    if answer and 0 <= answer["element"] < len(open_links):
        return open_links[answer["element"]], answer["reason"], "AI"
    for word in PAYMENT_WORDS:
        for link in open_links:
            if re.search(rf"\b{word}", link["text"], re.I):
                return link, f"No payment details yet, and this link says '{link['text']}'", "Rule"
    return None, "No link looks connected to payment", "Rule"


def _save(folder: Path, name: str, data: bytes, hashes: dict) -> None:
    (folder / name).write_bytes(data)
    hashes[name] = hashlib.sha256(data).hexdigest()


def visit(store: Store, url: str, port: int = DEMO_PORT) -> dict:
    """Investigate one site and store a new, separate evidence folder."""
    domain = domain_of(url)
    if not allowed(url):
        raise ValueError("The prototype only opens the local .test dummy sites")
    started = why.now()
    with store.connect() as db:
        visit_id = db.execute("INSERT INTO visits(domain, url, at, result) VALUES (?,?,?,?)",
                              (domain, url, started, "Running")).lastrowid
        step = why.record(db, domain, "Opened the website", "A complaint names this website", url)
    folder = store.evidence / f"visit-{visit_id}"
    folder.mkdir(exist_ok=True)
    hashes, texts, payments, final, title, result = {}, [], [], url, "", "Opened"

    with sync_playwright() as play:
        browser = play.chromium.launch(args=[
            f"--host-resolver-rules=MAP *.test 127.0.0.1:{port}", "--no-proxy-server"])
        context = browser.new_context(accept_downloads=False, service_workers="block",
                                      viewport={"width": 1100, "height": 800})
        context.route("**/*", guard)
        tab = context.new_page()
        visited: set[str] = set()
        try:
            response = tab.goto(url, timeout=15000)
            if response and response.status >= 400:
                result = f"Page unavailable (HTTP {response.status})"
            for number in range(1, MAX_STEPS + 1):
                final, title = tab.url, tab.title()
                visited.add(tab.url)
                body = tab.inner_text("body")
                texts.append(body)
                shot = tab.screenshot(full_page=True)
                _save(folder, f"step-{number}.png", shot, hashes)
                _save(folder, f"step-{number}.html", tab.content().encode(), hashes)
                payments = payments_from(read_qr(shot), body)
                with store.connect() as db:
                    why.finish(db, step, f"Saved screenshot step-{number}.png")
                    if payments:
                        seen = why.record(db, domain, "Stopped: payment details found",
                                          "The page shows where the money should go",
                                          f"step-{number}.png")
                        why.finish(db, seen, ", ".join(p["value"] for p in payments))
                        break
                links = tab.eval_on_selector_all(
                    "a[href]", "els => els.map(e => ({text: e.innerText.trim(), href: e.href}))")
                link, reason, decided_by = choose_link(links, visited)
                with store.connect() as db:
                    step = why.record(db, domain, f"Opened '{link['text']}'" if link else "Stopped",
                                      reason, f"step-{number}.png", decided_by)
                if not link:
                    break
                tab.goto(link["href"], timeout=15000)
        except BrowserError as error:
            result = "Failed: " + error.message.splitlines()[0]
            with store.connect() as db:
                why.finish(db, step, result)
        finally:
            browser.close()

    record = {"url": url, "final_url": final, "title": title, "at": started,
              "result": result, "payments": payments, "hashes": hashes}
    (folder / "manifest.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    with store.connect() as db:
        db.execute("UPDATE visits SET final_url=?, result=?, title=?, text=?, payments=?, folder=?"
                   " WHERE id=?", (final, result, title, "\n".join(texts),
                                   json.dumps(payments), folder.name, visit_id))
    return {"id": visit_id, **record}


def verify(store: Store, visit_id: int) -> dict[str, bool]:
    """Recalculate each hash. False means the file was changed or removed."""
    folder = store.evidence / f"visit-{int(visit_id)}"
    hashes = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["hashes"]
    return {name: (folder / name).is_file()
            and hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected
            for name, expected in hashes.items()}
