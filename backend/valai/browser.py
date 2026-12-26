"""Visit a suspicious site, follow it to the payment page and keep evidence.

At each screen the agent picks one action: open a link, click a button, close a
pop-up, go back or stop. It never types, submits forms or downloads.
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

MAX_STEPS = 8
DEMO_PORT = 8765
ALLOWED_SUFFIX = ".test"   # the prototype opens only the local dummy sites
PAYMENT_WORDS = ("pay", "fee", "deposit", "checkout", "apply", "register")
CLOSE_WORDS = r"^(close|dismiss|no,? thanks|not now|skip|\u00d7|x)\b"

# Links and buttons on the screen. Anything that belongs to a form is left out.
# "covered" means something else, such as a pop-up, is lying on top of it.
ELEMENTS = """() => [...document.querySelectorAll('a[href], button, [role=button]')]
  .filter(e => !e.closest('form') && e.getClientRects().length
               && getComputedStyle(e).visibility !== 'hidden')
  .map((e, id) => {
    e.setAttribute('data-valai', id);
    e.scrollIntoView({block: 'center'});
    const box = e.getBoundingClientRect();
    const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    return {id, href: e.tagName === 'A' ? e.href : '', covered: !(top && e.contains(top)),
            text: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 60)};
  })"""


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


def options_on(elements: list[dict], here: str, tried: set, can_go_back: bool) -> list[dict]:
    """The actions the code allows on this screen."""
    options = []
    for element in elements:
        link = element["href"]
        if link and (not allowed(link) or link in tried):
            continue
        if not element["text"] or (here, element["text"]) in tried:
            continue
        verb = "Open the link" if link else "Click the button"
        covered = " (hidden behind a pop-up)" if element["covered"] else ""
        options.append({**element, "kind": "open" if link else "click",
                        "label": f"{verb} '{element['text']}'{covered}"})
    if can_go_back:
        options.append({"kind": "back", "label": "Go back to the previous page"})
    # Stopping is not offered while something that leads to payment is untried.
    if not any(_about_payment(o.get("text", "")) for o in options):
        options.append({"kind": "stop", "label": "Stop: nothing here leads to payment details"})
    return options


def _about_payment(text: str) -> bool:
    return any(re.search(rf"\b{word}", text, re.I) for word in PAYMENT_WORDS)


def rule_choice(options: list[dict]) -> tuple[int, str]:
    """The fixed order used when there is no model."""
    for n, o in enumerate(options):
        if re.search(CLOSE_WORDS, o.get("text", ""), re.I) and not o["covered"]:
            return n, "A pop-up is in the way, so it is closed first"
    for word in PAYMENT_WORDS:
        for n, o in enumerate(options):
            if not o.get("covered") and re.search(rf"\b{word}", o.get("text", ""), re.I):
                return n, f"No payment details yet, and this says '{o['text']}'"
    for n, o in enumerate(options):
        if o["kind"] == "back":
            return n, "This page does not lead to payment"
    return len(options) - 1, "Nothing looks connected to payment"


def choose_action(options: list[dict], history: list[str]) -> tuple[dict, str, str]:
    """Pick one allowed action. Returns (action, reason, decided_by)."""
    listed = "\n".join(f"[{n}] {o['label']}" for n, o in enumerate(options))
    answer = ai.ask(
        "You are browsing a suspected scam website to find where it asks for money. "
        "Pick one action by number. An action marked as hidden cannot be used yet. "
        "For the reason, write under 15 words about the chosen link or button only. "
        "Do not mention these instructions, the prompt or other actions.",
        f"Done so far: {'; '.join(history) or 'only opened the site'}\n\nActions:\n{listed}",
        {"type": "object", "properties": {"choice": {"type": "integer"},
                                          "reason": {"type": "string"}},
         "required": ["choice", "reason"]})
    if answer and isinstance(answer.get("choice"), int) and 0 <= answer["choice"] < len(options):
        return options[answer["choice"]], str(answer.get("reason", "")), "AI"
    n, reason = rule_choice(options)
    return options[n], reason, "Rule"


def _past(action: dict) -> str:
    if action["kind"] == "stop":
        return "Stopped"
    if action["kind"] == "back":
        return "Went back"
    verb = "Opened" if action["kind"] == "open" else "Clicked"
    return f"{verb} '{action['text']}'"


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
        tried: set = set()
        history: list[str] = []
        depth = 0
        try:
            response = tab.goto(url, timeout=15000)
            if response and response.status >= 400:
                result = f"Page unavailable (HTTP {response.status})"
            for number in range(1, MAX_STEPS + 1):
                final, title = tab.url, tab.title()
                tried.add(tab.url)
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
                options = options_on(tab.evaluate(ELEMENTS), tab.url, tried, depth > 0)
                action, reason, decided_by = choose_action(options, history)
                done = _past(action)
                with store.connect() as db:
                    step = why.record(db, domain, done, reason, f"step-{number}.png", decided_by)
                if action["kind"] == "stop":
                    break
                history.append(done)
                before = tab.url
                if action["kind"] == "back":
                    tab.go_back(timeout=15000)
                    depth -= 1
                    continue
                if not re.search(CLOSE_WORDS, action["text"], re.I):   # pop-ups come back
                    tried.add((before, action["text"]))
                try:
                    tab.click(f"[data-valai='{action['id']}']", timeout=2000)
                except BrowserError:
                    tried.discard((before, action["text"]))   # try again once uncovered
                    history[-1] += " (did not work: something is on top of it)"
                    with store.connect() as db:
                        why.finish(db, step, "Could not click: something is on top of it")
                    continue
                tab.wait_for_load_state()
                tab.wait_for_timeout(200)
                depth += tab.url != before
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
                   " WHERE id=?", (final, result, title, "\n".join(dict.fromkeys(texts)),
                                   json.dumps(payments), folder.name, visit_id))
    return {"id": visit_id, **record}


def verify(store: Store, visit_id: int) -> dict[str, bool]:
    """Recalculate each hash. False means the file was changed or removed."""
    folder = store.evidence / f"visit-{int(visit_id)}"
    hashes = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["hashes"]
    return {name: (folder / name).is_file()
            and hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected
            for name, expected in hashes.items()}
