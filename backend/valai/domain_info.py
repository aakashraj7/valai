"""Live details of a real domain. Only the domain name leaves this machine."""
import re
import socket
import ssl

import httpx

BOOTSTRAP = "https://data.iana.org/rdap/dns.json"
NAME = re.compile(r"^(?=.{4,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}$")


def _events(record: dict) -> dict:
    names = {"registration": "created", "expiration": "expires", "last changed": "updated"}
    return {names[e["eventAction"]]: e["eventDate"][:10]
            for e in record.get("events", []) if e.get("eventAction") in names}


def _contact(entities: list, role: str, field: str) -> str:
    for entity in entities:
        if role in entity.get("roles", []):
            for item in entity.get("vcardArray", [None, []])[1]:
                if item[0] == field and item[3]:
                    return item[3]
        nested = _contact(entity.get("entities", []), role, field)
        if nested:
            return nested
    return ""


def rdap(domain: str) -> dict:
    services = httpx.get(BOOTSTRAP, timeout=10).json()["services"]
    base = next((urls[0] for tlds, urls in services if domain.rsplit(".", 1)[1] in tlds), None)
    if not base:
        return {"note": "This domain ending has no RDAP service"}
    reply = httpx.get(f"{base.rstrip('/')}/domain/{domain}", timeout=15, follow_redirects=True)
    reply.raise_for_status()
    record = reply.json()
    entities = record.get("entities", [])
    return {"registrar": _contact(entities, "registrar", "fn"),
            "abuse_email": _contact(entities, "abuse", "email"),
            "status": ", ".join(record.get("status", [])),
            "nameservers": [n["ldhName"].lower() for n in record.get("nameservers", [])],
            **_events(record)}


def host_for(domain: str) -> str:
    """Some domains serve their website only on the www name."""
    for host in (domain, f"www.{domain}"):
        try:
            socket.getaddrinfo(host, 443)
            return host
        except OSError:
            continue
    return domain


def addresses(domain: str) -> list[str]:
    return sorted({a[4][0] for a in socket.getaddrinfo(host_for(domain), 443)})


def certificate(domain: str) -> dict:
    domain = host_for(domain)
    with socket.create_connection((domain, 443), timeout=10) as raw:
        with ssl.create_default_context().wrap_socket(raw, server_hostname=domain) as secure:
            cert = secure.getpeercert()
    issuer = dict(item[0] for item in cert["issuer"])
    return {"issuer": issuer.get("organizationName", ""), "valid_until": cert["notAfter"]}


def lookup(domain: str) -> dict:
    domain = domain.strip().lower().removeprefix("www.")
    if not NAME.match(domain):
        raise ValueError("Enter a domain name such as nic.in")
    result = {"domain": domain}
    for key, task in (("registration", rdap), ("certificate", certificate),
                      ("ip_addresses", addresses)):
        try:
            result[key] = task(domain)
        except (OSError, httpx.HTTPError, ValueError, KeyError) as error:
            result[key] = {"note": f"Not available: {type(error).__name__}"}
    return result
