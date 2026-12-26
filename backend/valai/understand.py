"""Say what kind of crime a complaint describes, who it names and how the victim
was approached. The local model does this; fixed keyword rules take over
without it. A name the model returns is kept only if the complaint says it."""
import json
import re

from . import ai
from .db import Store
from .extract import extract

TYPES = ("Job fraud", "Loan fraud", "Investment fraud", "Banking or phishing fraud",
         "Shopping fraud", "Online threat or harassment", "Fake profile or impersonation",
         "Other")
CHANNELS = ("SMS", "Phone call", "WhatsApp", "Telegram", "Social media", "Website", "Email",
            "Unknown")

# Checked in this order; the first match wins.
RULES = (
    ("Online threat or harassment", r"threat|blackmail|abus|harass|morph|miratt|மிரட்ட"),
    ("Fake profile or impersonation", r"fake (profile|account|id)|pretend|impersonat|போலி கணக்கு"),
    ("Job fraud", r"\b(job|resume|work.from.home|recruit|velai)|வேலை"),
    ("Loan fraud", r"\bloan|kadan|கடன்"),
    ("Investment fraud", r"\b(invest|double|returns|trading|crypto)|முதலீடு"),
    ("Banking or phishing fraud", r"\b(bank|kyc|otp|atm|debit|credit card)|வங்கி"),
    ("Shopping fraud", r"\b(shop|order|delivery|product|parcel)|ஆர்டர்"),
)
CHANNEL_RULES = (("WhatsApp", r"whats ?app|வாட்ஸ்"), ("Telegram", r"telegram|t\.me|டெலிகிராம்"),
                 ("Social media", r"instagram|insta\b|facebook|இன்ஸ்டா"), ("SMS", r"\bsms\b"),
                 ("Email", r"\b(e-?mail) (vandhuchu|received)|got an e-?mail"),
                 ("Phone call", r"\bcall|அழை|போன்"), ("Website", r"https?://|website|\.test\b"))

SCHEMA = {"type": "object",
          "properties": {"type": {"type": "string", "enum": list(TYPES)},
                         "names": {"type": "array", "items": {"type": "string"}},
                         "channel": {"type": "string", "enum": list(CHANNELS)}},
          "required": ["type", "names", "channel"]}
INSTRUCTION = (
    "Read one cybercrime complaint written in English, Tamil or Tanglish. Give: type, the "
    "kind of crime, using these meanings: "
    "Job fraud = money taken for a job, part-time work or paid tasks. "
    "Loan fraud = a loan offered or a loan app harassing for money. "
    "Investment fraud = promised returns, trading, shares, crypto, chit or savings schemes. "
    "Banking or phishing fraud = money or bank access taken by OTP, card details, UPI trick or "
    "a fake bank, KYC or bill link. "
    "Shopping fraud = paid for goods, tickets or a booking that never came or was not as sold. "
    "Online threat or harassment = threats, blackmail, abuse, or a fake police arrest scare. "
    "Fake profile or impersonation = someone pretends to be a real person or business. "
    "Other = hacking, lottery, ransomware, misuse of identity papers or anything else. names, the company, app or person names the suspect used, copied exactly "
    "as written (empty list if none; never the victim, a bank the victim uses, a phone "
    "number, ID or link); channel, how the suspect first reached the victim.")


def _first(rules, text: str, otherwise: str) -> str:
    return next((name for name, pattern in rules if re.search(pattern, text, re.I)), otherwise)


def by_rules(story: str) -> dict:
    return {"type": _first(RULES, story, "Other"), "names": [],
            "channel": _first(CHANNEL_RULES, story, "Unknown"), "decided_by": "Rule"}


def read(story: str) -> dict:
    answer = ai.ask(INSTRUCTION, story, SCHEMA)
    if not answer or answer.get("type") not in TYPES:
        return by_rules(story)
    lowered = story.lower()
    names = [n.strip() for n in answer.get("names") or []
             if isinstance(n, str) and len(n.strip()) > 2 and n.strip().lower() in lowered
             and not extract(n) and "@" not in n and ".test" not in n]
    channel = answer.get("channel")
    return {"type": answer["type"], "names": list(dict.fromkeys(names)),
            "channel": channel if channel in CHANNELS else "Unknown", "decided_by": "AI"}


def run(store: Store) -> int:
    """Read every complaint that has no insight yet, or only a rule's one."""
    with store.connect() as db:
        rows = db.execute(
            "SELECT c.id, c.story FROM complaints c LEFT JOIN insights i ON i.complaint_id=c.id"
            " WHERE i.complaint_id IS NULL" + (" OR i.decided_by='Rule'" if ai.backend() else "")
        ).fetchall()
    for row in rows:
        found = read(row["story"] or "")
        with store.connect() as db:
            db.execute("INSERT OR REPLACE INTO insights VALUES (?,?,?,?,?)",
                       (row["id"], found["type"], json.dumps(found["names"]), found["channel"],
                        found["decided_by"]))
    return len(rows)
