import os
import socket
from pathlib import Path
import pytest
from sqlalchemy.engine.url import make_url

ROOT = Path(__file__).resolve().parents[1]
local_url = ROOT / "local_data/test-database-url.txt"
test_url = (
    os.getenv("KHOJRA_TEST_DATABASE_URL")
    or os.getenv("DATABASE_URL")
    or (local_url.read_text().strip() if local_url.exists() else "")
)
if not test_url or not (make_url(test_url).database or "").endswith("_test"):
    raise RuntimeError("Tests require a PostgreSQL URL with a *_test database name")
os.environ["DATABASE_URL"] = test_url
os.environ["KHOJRA_ALLOW_LIVE_IMPORT"] = "false"
os.environ["KHOJRA_ALLOW_JSEARCH_AUDIT"] = "false"


@pytest.fixture(autouse=True)
def external_network_disabled(monkeypatch):
    original = socket.socket.connect

    def guarded(sock, address):
        if isinstance(address, tuple) and address[0] not in {
            "127.0.0.1",
            "::1",
            "localhost",
        }:
            raise AssertionError("External network disabled in offline tests")
        return original(sock, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    from alembic.config import Config
    from alembic import command
    from backend.app.db import engine
    from backend.app.import_fixtures import import_file
    from sqlalchemy import text

    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE api_usage, job_embeddings, saved_jobs, user_profiles, demo_users, jobs"
            )
        )
    assert not import_file(ROOT / "data/synthetic_jobs.json")["errors"]
    yield
    engine.dispose()
