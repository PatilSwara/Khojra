import os
import socket
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ["DATABASE_URL"] = (
    (ROOT / "local_data/test-database-url.txt").read_text().strip()
)
os.environ["KHOJRA_ALLOW_LIVE_IMPORT"] = "false"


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
            text("TRUNCATE job_embeddings, saved_jobs, user_profiles, demo_users, jobs")
        )
    assert not import_file(ROOT / "data/synthetic_jobs.json")["errors"]
    yield
    engine.dispose()
