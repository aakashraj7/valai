from fastapi.testclient import TestClient

from valai.app import create_app

from conftest import DATA


def test_upload_and_queues(store):
    client = TestClient(create_app(store))
    with open(DATA / "today_complaints.csv", "rb") as handle:
        assert client.post("/api/upload", files={"file": ("t.csv", handle)}).json()["added"] == 8
    assert len(client.get("/api/complaints?section=today").json()) == 8
    assert [c["number"] for c in client.get("/api/complaints?section=pending").json()] == ["TN-2026-0107"]


def test_bad_requests_are_refused(store):
    client = TestClient(create_app(store))
    assert client.post("/api/upload", files={"file": ("t.exe", b"x")}).status_code == 400
    assert client.get("/api/domain?name=localhost").status_code == 400
    assert client.get("/api/evidence/1/..%2Fvalai.db").status_code == 404
