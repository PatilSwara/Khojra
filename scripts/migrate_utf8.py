"""One-time, non-destructive move from the original Windows-1252 databases."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, func, select, text

from backend.app.db import engine as source_engine
from backend.app.models import (
    ApiUsage,
    DemoUser,
    Job,
    JobEmbedding,
    SavedJob,
    UserProfile,
)

ROOT = Path(__file__).resolve().parents[1]
TARGET_APP = "khojra_utf8"
TARGET_TEST = "khojra_utf8_test"
TABLES = (Job, DemoUser, UserProfile, SavedJob, JobEmbedding, ApiUsage)


def ensure_database(admin, name: str) -> None:
    with admin.connect() as connection:
        encoding = connection.scalar(
            text(
                "SELECT pg_encoding_to_char(encoding) FROM pg_database WHERE datname=:name"
            ),
            {"name": name},
        )
        if encoding is None:
            # These names are fixed constants, not external input.
            connection.execute(
                text(
                    f"CREATE DATABASE {name} WITH TEMPLATE template0 "
                    "ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C'"
                )
            )
            encoding = "UTF8"
        if encoding != "UTF8":
            raise RuntimeError(f"{name} exists but is not UTF8")


def set_local_url(path: Path, url: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(url, encoding="utf-8")
    os.replace(temporary, path)


def migrate() -> dict[str, int]:
    source_url = source_engine.url
    if source_url.database == TARGET_APP:
        raise RuntimeError("The application already points to the UTF8 database")
    if source_url.database != "khojra":
        raise RuntimeError("Expected the original khojra application database")

    admin = create_engine(
        source_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    try:
        ensure_database(admin, TARGET_APP)
        ensure_database(admin, TARGET_TEST)
    finally:
        admin.dispose()

    target_url = source_url.set(database=TARGET_APP)
    test_url = source_url.set(database=TARGET_TEST)
    child_env = {
        **os.environ,
        "DATABASE_URL": target_url.render_as_string(hide_password=False),
    }
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=child_env,
        check=True,
    )

    target_engine = create_engine(target_url, pool_pre_ping=True)
    counts = {}
    try:
        with source_engine.connect() as source, target_engine.begin() as target:
            if target.scalar(text("SHOW SERVER_ENCODING")) != "UTF8":
                raise RuntimeError("Target database encoding is not UTF8")
            if any(
                target.scalar(select(func.count()).select_from(model))
                for model in TABLES
            ):
                raise RuntimeError("Target database has data; refusing to overwrite it")
            for model in TABLES:
                table = model.__table__
                columns = [
                    column for column in table.columns if column.computed is None
                ]
                rows = [
                    dict(row) for row in source.execute(select(*columns)).mappings()
                ]
                if rows:
                    target.execute(table.insert(), rows)
                copied = target.scalar(select(func.count()).select_from(table))
                if copied != len(rows):
                    raise RuntimeError(f"Copy count mismatch for {table.name}")
                counts[table.name] = copied
    finally:
        target_engine.dispose()

    local_data = ROOT / "local_data"
    set_local_url(
        local_data / "database-url.txt",
        target_url.render_as_string(hide_password=False),
    )
    set_local_url(
        local_data / "test-database-url.txt",
        test_url.render_as_string(hide_password=False),
    )
    return counts


if __name__ == "__main__":
    print(migrate())
