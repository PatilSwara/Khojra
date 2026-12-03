import os
from pathlib import Path
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[2]


def database_url():
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    config = ROOT / "local_data/database-url.txt"
    if not config.exists():
        raise RuntimeError("Run npm run db first to configure the local database.")
    return config.read_text().strip()


engine = create_engine(
    database_url(), pool_pre_ping=True, connect_args={"connect_timeout": 3}
)
