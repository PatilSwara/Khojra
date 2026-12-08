import json
import socket
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db import engine
from backend.app.import_fixtures import import_file

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def search(**params):
    response = client.get("/api/search", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_keyword_and_exclusions():
    ids = {j["id"] for j in search(q="Python", page_size=50)["items"]}
    assert "fixture-001" in ids
    assert "fixture-006" not in ids
    assert "fixture-009" not in ids


def test_java_is_not_javascript():
    ids = {j["id"] for j in search(q="Java")["items"]}
    assert "fixture-007" in ids
    assert "fixture-008" not in ids


def test_alias_and_filters():
    assert search(location="Gurgaon")["total"] == 2
    assert all(j["work_mode"] == "remote" for j in search(work_mode="remote")["items"])
    assert search(role="qa")["total"] == 1


def test_unknown_duration():
    loose = search(max_duration=3, include_unknown=True, page_size=50)
    strict = search(max_duration=3, include_unknown=False, page_size=50)
    assert "fixture-004" in {j["id"] for j in loose["items"]}
    assert "fixture-004" not in {j["id"] for j in strict["items"]}
    assert "fixture-002" not in {j["id"] for j in loose["items"]}


def test_stipend_unknown_policy():
    assert search(min_stipend=20000, include_unknown=False)["total"] == 0
    assert (
        search(min_stipend=20000, include_unknown=True)["items"][0]["id"]
        == "fixture-004"
    )


def test_empty_and_limits():
    assert search(q="unfindablexyz")["total"] == 0
    assert client.get("/api/search?page_size=1000").status_code == 422
    assert client.get("/api/search?max_duration=-1").status_code == 422
    assert client.get("/api/jobs/not-found").status_code == 404


def test_pagination():
    a = search(page=1, page_size=3)
    b = search(page=2, page_size=3)
    assert a["total"] == b["total"] == 12
    assert not {j["id"] for j in a["items"]} & {j["id"] for j in b["items"]}
    assert a == search(page=1, page_size=3)


def test_idempotent_import_and_update(tmp_path):
    assert import_file(ROOT / "data/synthetic_jobs.json")["changed"] == 0
    row = json.loads((ROOT / "data/synthetic_jobs.json").read_text())[0]
    row["description"] = "Updated synthetic text"
    path = tmp_path / "change.json"
    path.write_text(json.dumps([row]))
    assert import_file(path)["changed"] == 1
    assert (
        client.get("/api/jobs/fixture-001").json()["description"] == row["description"]
    )
    import_file(ROOT / "data/synthetic_jobs.json")


def test_partial_import(tmp_path):
    row = json.loads((ROOT / "data/synthetic_jobs.json").read_text())[0]
    path = tmp_path / "partial.json"
    path.write_text(json.dumps([{"bad": True}, row]))
    result = import_file(path)
    assert len(result["errors"]) == 1
    assert result["read"] == 2


def test_external_network_blocked():
    with socket.socket() as sock:
        with pytest.raises(AssertionError, match="External network"):
            sock.connect(("203.0.113.1", 443))


def test_live_flag_rejected(monkeypatch):
    monkeypatch.setenv("KHOJRA_ALLOW_LIVE_IMPORT", "true")
    with pytest.raises(RuntimeError, match="explicit audit CLI"):
        with TestClient(app):
            pass


def test_database_index():
    from sqlalchemy import text

    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname='ix_jobs_search'")
        ).scalar_one()
    assert "gin" in result.lower()
