"""Start the dummy sites and the VALAI server on this machine."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "demo")]

import uvicorn  # noqa: E402

import sites  # noqa: E402
from valai.app import create_app  # noqa: E402

if __name__ == "__main__":
    sites.start()
    print("VALAI is at http://127.0.0.1:8000")
    uvicorn.run(create_app(), host="127.0.0.1", port=8000, log_level="warning")
