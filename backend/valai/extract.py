"""Find cyber indicators in free complaint text (English, Tamil, Tanglish).

Patterns run first because they give the same answer every time.
"""
import re
from urllib.parse import urlsplit

URL = re.compile(
    r"(?<![@\w.-])(?:(?:https?|hxxps?)://)?"
    r"(?:www\.)?(?:[a-z0-9-]+\.)+(?:test|example|com|in|org|net|co|sbi|info|xyz|me|top|online|site|shop|live|club|app)"
    r"(?![\w-])(?:/[^\s<>\"']*)?", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
UPI = re.compile(r"\b[a-z0-9][a-z0-9._-]{1,255}@[a-z][a-z0-9]{1,63}\b(?![.-]?\w)", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
ACCOUNT = re.compile(r"(?:a/c|account|acc(?:ount)? no)\D{0,15}(\d{9,18})", re.I)

SOCIAL_HOSTS = {"t.me": "telegram", "instagram.com": "instagram",
                "facebook.com": "facebook", "wa.me": "whatsapp"}


def normalise_phone(raw: str) -> str:
    return "+91" + re.sub(r"\D", "", raw)[-10:]


def domain_of(url: str) -> str:
    if "//" not in url:
        url = "http://" + url
    host = urlsplit(url).hostname or ""
    return host.removeprefix("www.").lower()


def normalise_url(raw: str) -> str:
    url = re.sub(r"^hxxp", "http", raw.rstrip(".,;)"), flags=re.I)
    return url if "//" in url else "http://" + url


def extract(text: str) -> list[tuple[str, str]]:
    """Return unique (kind, value) pairs in the order they are found."""
    text = (text or "").replace("[.]", ".")
    found: list[tuple[str, str]] = []

    def add(kind, value):
        if value and (kind, value) not in found:
            found.append((kind, value))

    for match in EMAIL.finditer(text):
        add("email", match.group().lower())
    without_email = EMAIL.sub(" ", text)
    for match in UPI.finditer(without_email):
        add("upi", match.group().lower())
    rest = UPI.sub(" ", without_email)

    for match in URL.finditer(rest):
        url = normalise_url(match.group())
        host = domain_of(url)
        path = urlsplit(url).path.strip("/")
        if host in SOCIAL_HOSTS and path:
            add(SOCIAL_HOSTS[host], path.split("/")[0].lower())
        else:
            add("domain", host)
            add("url", url)
    rest = URL.sub(" ", rest)

    for match in IFSC.finditer(rest):
        add("ifsc", match.group())
    for match in ACCOUNT.finditer(rest):
        add("account", match.group(1))
    accounts = {value for kind, value in found if kind == "account"}
    for match in PHONE.finditer(rest):
        if re.sub(r"\D", "", match.group()) not in accounts:
            add("phone", normalise_phone(match.group()))
    return found
