"""Dummy scam websites for the demo, served on this machine only.

The site is chosen by the Host header. Three job sites share one UPI ID and
phone number; a fourth only looks similar. POST /_admin/upi changes a UPI ID,
so that monitoring has something to detect.
"""
import io
import threading
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

import qrcode

PORT = 8765
GANG_UPI, GANG_PHONE = "hr.recruit@okaxis", "90000 11223"

SITES = {
    "careerhub-jobs.test": {"name": "CareerHub Jobs", "upi": GANG_UPI, "phone": GANG_PHONE, "fee": 499},
    "tn-jobportal.test": {"name": "TN Job Portal", "upi": GANG_UPI, "phone": GANG_PHONE, "fee": 499},
    "easywork-apply.test": {"name": "EasyWork", "upi": GANG_UPI, "phone": GANG_PHONE, "fee": 999},
    "careerhub-job.test": {"name": "CareerHub Jobs", "upi": None, "phone": "90000 99001", "fee": 0},
}


def qr_data_uri(text: str) -> str:
    buffer = io.BytesIO()
    qrcode.make(text).save(buffer, format="PNG")
    return "data:image/png;base64," + b64encode(buffer.getvalue()).decode()


def page(title: str, body: str) -> bytes:
    return (f"<!doctype html><meta charset='utf-8'><title>{title}</title>"
            "<style>body{font-family:sans-serif;max-width:640px;margin:32px auto;padding:0 16px}"
            "a.btn{display:inline-block;background:#0b6;color:#fff;padding:12px 22px;"
            "border-radius:6px;text-decoration:none}small{color:#666}</style>"
            f"<h1>{title}</h1>{body}<p><small>DUMMY SITE FOR TESTING</small></p>").encode()


# Pages that lead nowhere, so the browser agent has a real choice to make.
OTHER_PAGES = {
    "/about": ("About us", "<p>We help job seekers across Tamil Nadu.</p>"),
    "/stories": ("Success stories", "<p>Thousands now earn from home.</p>"),
    "/privacy": ("Privacy Policy", "<p>Your details are safe with us.</p>"),
}
MENU = "<p>" + " | ".join(f"<a href='{path}'>{title}</a>"
                          for path, (title, _) in OTHER_PAGES.items()) + "</p>"
POPUP = ("<div id='popup' style='position:fixed;inset:0;background:#000a;display:flex;"
         "align-items:center;justify-content:center'><div style='background:#fff;"
         "padding:32px;border-radius:8px'><p>Join our channel for daily job alerts!</p>"
         "<button onclick=\"document.getElementById('popup').remove()\">Close</button>"
         "</div></div>")


def render(host: str, path: str) -> bytes | None:
    site = SITES.get(host)
    if not site:
        return None
    name, contact = site["name"], f"<p>Contact / WhatsApp: {site['phone']}</p>"
    if path == "/pay" and site["upi"]:
        link = f"upi://pay?pa={site['upi']}&pn={quote(name)}&am={site['fee']}&cu=INR"
        return page(f"{name} - Registration fee",
                    f"<p>Pay Rs {site['fee']} now. Offer closes today!</p>"
                    f"<img alt='Scan to pay' width='240' src='{qr_data_uri(link)}'>{contact}")
    if path == "/apply":
        next_step = ("<a class='btn' href='/pay'>Pay Fee</a>" if site["upi"]
                     else "<p>Send your resume by email.</p>")
        return page(f"{name} - Apply", "<p>Data entry job. Earn Rs 40,000 per month "
                    f"from home.</p>{next_step}{contact}")
    if path in OTHER_PAGES:
        title, body = OTHER_PAGES[path]
        return page(f"{name} - {title}", body)
    return page(name, f"{MENU}<p>Guaranteed work-from-home jobs. No experience needed.</p>"
                "<button onclick=\"location.href='/apply'\">Apply Now</button>"
                f"{contact}{POPUP}")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get("Host", "").split(":")[0]
        body = render(host, self.path.split("?")[0])
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body or b"Not found")

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        length = int(self.headers.get("Content-Length", 0))
        value = self.rfile.read(length).decode().strip()
        ok = len(parts) == 3 and parts[:2] == ["_admin", "upi"] and parts[2] in SITES and value
        if ok:
            SITES[parts[2]] = {**SITES[parts[2]], "upi": value}
        self.send_response(204 if ok else 404)
        self.end_headers()

    def log_message(self, *args):
        pass


def start(port: int = PORT) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    print(f"Dummy sites on 127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
