"""Explicit local fixture import. No provider integration exists in Stage 4."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy.dialects.postgresql import insert
from backend.app.db import engine
from backend.app.models import Job


class Fixture(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=80)
    title: str
    company: str
    description: str
    skills: list[str]
    location: str
    work_mode: str
    role: str
    eligible_countries: list[str] | None
    duration_months: int | None = Field(ge=1)
    stipend_monthly_inr: int | None = Field(ge=0)
    graduation_years: list[int] | None
    status: str
    is_internship: StrictBool
    synthetic: StrictBool
    url: str


def import_file(path: Path):
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Fixture must be a JSON list")
    updated = 0
    errors = []
    for index, raw in enumerate(records):
        try:
            row = Fixture.model_validate(raw).model_dump()
            if not row["synthetic"] or not row["url"].startswith(
                "https://example.invalid/"
            ):
                raise ValueError("Only synthetic .invalid fixtures accepted")
            row["location"] = {"Bangalore": "Bengaluru", "Gurgaon": "Gurugram"}.get(
                row["location"], row["location"]
            )
            row["skill_text"] = " ".join(row["skills"])
            row["content_hash"] = hashlib.sha256(
                json.dumps(row, sort_keys=True).encode()
            ).hexdigest()
            row["imported_at"] = datetime.now(timezone.utc)
            stmt = insert(Job).values(**row)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Job.id],
                set_={k: stmt.excluded[k] for k in row if k != "id"},
                where=Job.content_hash != stmt.excluded.content_hash,
            ).returning(Job.id)
            with engine.begin() as connection:
                updated += len(connection.execute(stmt).scalars().all())
        except Exception as error:
            errors.append({"record": index, "error": str(error).split("\n")[0]})
    return {"read": len(records), "changed": updated, "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    print(json.dumps(import_file(parser.parse_args().path), indent=2))
