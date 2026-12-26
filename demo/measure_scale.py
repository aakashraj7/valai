"""Load made-up complaints in bulk and time the identity lookup used by the
identity page. Writes to a temporary folder."""
import random
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from valai import history  # noqa: E402
from valai.db import Store  # noqa: E402

if __name__ == "__main__":
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    home = Path(tempfile.mkdtemp())
    store = Store(home)
    random.seed(1)
    phones = total // 3          # so numbers repeat across complaints
    started = time.time()
    with store.connect() as db:
        db.executemany(
            "INSERT INTO identities(id, kind, value) VALUES (?, 'phone', ?)",
            ((n, f"+91{9000000000 + n}") for n in range(1, phones + 1)))
        db.executemany(
            "INSERT INTO complaints(id, number, date, story, batch) VALUES (?,?,?,?,'past')",
            ((n, f"SCALE-{n}", "2026-01-01", "made-up complaint")
             for n in range(1, total + 1)))
        db.executemany(
            "INSERT OR IGNORE INTO mentions VALUES (?,?,'story')",
            ((n, random.randint(1, phones)) for n in range(1, total + 1) for _ in range(2)))
    print(f"Loaded {total:,} complaints in {time.time() - started:.0f}s; database "
          f"{store.path.stat().st_size / 1e6:.0f} MB")
    times = []
    with store.connect() as db:
        for _ in range(1000):
            value = f"+91{9000000000 + random.randint(1, phones)}"
            start = time.perf_counter()
            history.complaints_for(db, "phone", value)
            times.append((time.perf_counter() - start) * 1000)
    times.sort()
    print(f"1000 lookups: median {statistics.median(times):.2f} ms, "
          f"95th percentile {times[949]:.2f} ms, slowest {times[-1]:.2f} ms")
    shutil.rmtree(home, ignore_errors=True)
