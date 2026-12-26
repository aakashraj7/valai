"""REST API used by the React screens."""
import json
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, ai, browser, domain_info, export, history, linking, notice, pipeline, review, scoring, understand, why
from .db import Store
from .ingest import import_complaints, import_lists

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "demo"))
import sites  # noqa: E402  (dummy sites used by the demo)

MAX_UPLOAD = 5 * 1024 * 1024
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class Decision(BaseModel):
    subject: str
    verdict: str
    officer: str
    website_type: str = ""
    remarks: str = ""


def seed(store: Store) -> None:
    """Load the police lists and the older complaints once."""
    data = ROOT / "demo" / "data"
    import_lists(store, data)
    import_complaints(store, "past_complaints.csv", (data / "past_complaints.csv").read_bytes(), "past")
    with store.connect() as db:
        done = db.execute("SELECT 1 FROM reviews").fetchone()
        for number in ("TN-2026-0219", "TN-2026-0302"):
            if not done:
                review.decide(db, number, "Accepted", "Earlier officer", remarks="Earlier case")


def create_app(store: Store | None = None) -> FastAPI:
    store = store or Store()
    seed(store)
    app = FastAPI(title="VALAI prototype")
    busy = threading.Lock()   # one browser job at a time

    def fail(error: Exception):
        raise HTTPException(400, str(error))

    @app.get("/api/status")
    def status():
        with store.connect() as db:
            count = lambda sql: db.execute(sql).fetchone()[0]
            return {"ai": ai.name(),
                    "complaints": count("SELECT COUNT(*) FROM complaints"),
                    "identities": count("SELECT COUNT(*) FROM identities"),
                    "websites": count("SELECT COUNT(*) FROM scores"),
                    "pending": count("SELECT COUNT(*) FROM complaints WHERE review_status='Pending'")}

    @app.post("/api/upload")
    def upload(file: UploadFile):
        data = file.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "File is larger than 5 MB")
        try:
            return import_complaints(store, file.filename or "", data)
        except (ValueError, UnicodeDecodeError, KeyError, OSError) as error:
            fail(error)

    @app.post("/api/analyse")
    def analyse():
        with busy:
            read = understand.run(store)
            return {"complaints": read, "websites": len(pipeline.analyse(store))}

    @app.get("/api/complaints")
    def complaints(section: str = "today"):
        if section not in ("today", "pending", "global"):
            raise HTTPException(400, "Unknown section")
        with store.connect() as db:
            return review.queue(db, section)

    @app.post("/api/complaints/{number}/agent")
    def run_agent(number: str):
        with busy:
            try:
                return {"steps": agent.investigate(store, number)}
            except ValueError as error:
                fail(error)

    @app.get("/api/websites")
    def website_list():
        with store.connect() as db:
            result = []
            for row in db.execute("SELECT detail FROM scores").fetchall():
                data = json.loads(row["detail"])
                verdict = db.execute("SELECT verdict FROM reviews WHERE subject=?",
                                     (data["domain"],)).fetchone()
                result.append({"domain": data["domain"], "type": data["type"],
                               "website": data["website"], "payment": data["payment"],
                               "status": history.domain_status(db, data["domain"]),
                               "verdict": verdict["verdict"] if verdict else "Pending"})
            return sorted(result, key=lambda r: -(r["website"]["percent"] or 0))

    @app.get("/api/websites/{domain}")
    def website(domain: str):
        with store.connect() as db:
            stored = db.execute("SELECT detail FROM scores WHERE domain=?", (domain,)).fetchone()
            if not stored:
                raise HTTPException(404, "Website not analysed")
            visits = [dict(v) for v in db.execute(
                "SELECT id, url, final_url, at, result, title, payments, folder, changes"
                " FROM visits WHERE domain=? ORDER BY id DESC", (domain,))]
            for v in visits:
                v["payments"] = json.loads(v["payments"] or "[]")
                v["changes"] = json.loads(v["changes"] or "[]")
                folder = store.evidence / (v["folder"] or "-")
                v["screenshots"] = sorted(p.name for p in folder.glob("*.png"))
            review_row = db.execute("SELECT * FROM reviews WHERE subject=?", (domain,)).fetchone()
            return {**json.loads(stored["detail"]), "visits": visits,
                    "status": history.domain_status(db, domain),
                    "listings": history.listed(db, domain),
                    "lookalikes": history.lookalikes(db, domain),
                    "complaints": history.complaints_for(db, "domain", domain),
                    "review": dict(review_row) if review_row else None,
                    "why": why.trail(db, domain),
                    "notice_checks": notice.checks(store, db, domain)}

    @app.get("/api/evidence/{visit_id}/verify")
    def verify(visit_id: int):
        try:
            files = browser.verify(store, visit_id)
        except OSError:
            raise HTTPException(404, "No evidence for this visit")
        with store.connect() as db:
            return {"files": files, "trail_intact": why.verify_chain(db) is None}

    @app.get("/api/evidence/{visit_id}/{name}")
    def evidence(visit_id: int, name: str):
        folder = store.evidence / f"visit-{visit_id}"
        allowed = {p.name: p for p in folder.glob("*.png")}
        if name not in allowed:
            raise HTTPException(404, "File not found")
        return FileResponse(allowed[name])

    @app.post("/api/review")
    def decide(decision: Decision):
        with store.connect() as db:
            try:
                review.decide(db, decision.subject, decision.verdict, decision.officer,
                              decision.website_type, decision.remarks)
            except ValueError as error:
                fail(error)
        return {"ok": True}

    @app.get("/api/links")
    def links():
        with store.connect() as db:
            return linking.build(db)

    @app.get("/api/identity")
    def identity(kind: str, value: str):
        with store.connect() as db:
            return {"kind": kind, "value": value,
                    "complaints": history.complaints_for(db, kind, value)}

    @app.post("/api/websites/{domain}/recheck")
    def recheck(domain: str):
        with busy:
            try:
                return pipeline.recheck(store, domain)
            except ValueError as error:
                fail(error)

    @app.get("/api/websites/{domain}/notice")
    def draft(domain: str, format: str = "docx"):
        with store.connect() as db:
            try:
                make = notice.draft_pdf if format == "pdf" else notice.draft
                body = make(store, db, domain)
            except ValueError as error:
                fail(error)
            why.record(db, domain, "Drafted a notice", "All notice checks passed",
                       "Officer review", "Officer")
        kind, ending = ("application/pdf", "pdf") if format == "pdf" else (DOCX, "docx")
        return Response(body, media_type=kind, headers={
            "Content-Disposition": f'attachment; filename="draft-notice.{ending}"'})

    @app.get("/api/export.xlsx")
    def export_file():
        with store.connect() as db:
            return Response(export.workbook(db), media_type=XLSX,
                            headers={"Content-Disposition": 'attachment; filename="valai.xlsx"'})

    @app.get("/api/domain")
    def domain_lookup(name: str):
        try:
            return domain_info.lookup(name)
        except ValueError as error:
            fail(error)

    built = ROOT / "frontend" / "dist"
    if built.is_dir():
        app.mount("/", StaticFiles(directory=built, html=True), name="screens")
    return app
