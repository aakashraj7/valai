"""Let the browser agent explore every dummy site with the local model and print
each choice. Needs a model running; see the README."""
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "demo")]

import sites  # noqa: E402
from valai import ai, browser  # noqa: E402
from valai.db import Store  # noqa: E402

PORT = 8794

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not ai.backend():
        sys.exit("No local model is running")
    print("Model:", ai.name())
    server = sites.start(PORT)
    for domain in sites.SITES:
        store = Store(Path(tempfile.mkdtemp()))
        started = time.time()
        seen = browser.visit(store, f"http://{domain}/", PORT)
        found = ", ".join(p["value"] for p in seen["payments"]) or "none"
        print(f"\n{domain}: payment details {found}, {time.time() - started:.0f}s")
        with store.connect() as db:
            for row in db.execute("SELECT action, reason, decided_by FROM actions ORDER BY id"):
                print(f"  [{row['decided_by']}] {row['action']}: {row['reason']}")
    server.shutdown()
