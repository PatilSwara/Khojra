"""Replay a private JSearch snapshot into stored jobs without network access."""

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert

from backend.app.db import engine
from backend.app.jsearch import PROVIDER, canonical_url, safe_url, sanitize_job
from backend.app.models import Job

CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}
TITLE_CITY_NAMES = (
    "Ahmedabad",
    "Bangalore",
    "Bengaluru",
    "Chennai",
    "Delhi",
    "Gurgaon",
    "Gurugram",
    "Hyderabad",
    "Jaipur",
    "Kolkata",
    "Kolhapur",
    "Mumbai",
    "New Delhi",
    "Noida",
    "Pune",
    "Solapur",
)
TITLE_CITY_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(name) for name in sorted(TITLE_CITY_NAMES, key=len, reverse=True)
    )
    + r")\b",
    re.IGNORECASE,
)
TECHNOLOGY_PATTERNS = (
    ("Python", r"\bpython\b"),
    ("JavaScript", r"\bjavascript\b"),
    ("TypeScript", r"\btypescript\b"),
    ("Java", r"\bjava\b"),
    ("C++", r"(?<!\w)c\+\+(?:\d{2})?(?!\w)"),
    ("C#", r"(?<!\w)c#(?!\w)"),
    ("Rust", r"\brust\b"),
    ("SQL", r"\bsql\b"),
    ("PostgreSQL", r"\b(?:postgresql|postgres)\b"),
    ("MySQL", r"\bmysql\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Redis", r"\bredis\b"),
    ("React", r"\breact(?:js|\.js)?\b"),
    ("Angular", r"\bangular\b"),
    ("Vue", r"\bvue(?:js|\.js)?\b"),
    ("Node.js", r"\bnode(?:js|\.js| js)\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("Django", r"\bdjango\b"),
    ("Flask", r"\bflask\b"),
    ("Spring Boot", r"\bspring boot\b"),
    ("AWS", r"\baws\b"),
    ("Azure", r"\bazure\b"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes\b"),
    ("Git", r"\bgit\b"),
    ("Linux", r"\blinux\b"),
    ("TensorFlow", r"\btensorflow\b"),
    ("PyTorch", r"\bpytorch\b"),
)


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Snapshot timestamp needs a timezone")
    return parsed.astimezone(timezone.utc)


def _role(title: str) -> str:
    text = title.casefold()
    for pattern, role in (
        (r"\b(back[ -]?end)\b", "backend"),
        (r"\b(front[ -]?end|react(?:js|\.js)?)\b", "frontend"),
        (r"\b(data|analytics|analyst)\b", "data"),
        (r"\b(ai|ml|machine learning|artificial intelligence)\b", "ai"),
        (r"\b(qa|quality assurance|testing|tester)\b", "qa"),
        (
            r"\b(software|developer|engineer|full[ -]?stack)\b|(?<!\w)c\+\+(?!\w)",
            "software",
        ),
    ):
        if re.search(pattern, text):
            return role
    return "other"


def title_city_conflict(job: dict) -> bool:
    """Flag explicit city names in a title that disagree with the source city."""
    title = job.get("job_title") or ""
    mentioned = {
        CITY_ALIASES.get(match.group().casefold(), match.group()).casefold()
        for match in TITLE_CITY_PATTERN.finditer(title)
    }
    if not mentioned:
        return False
    city = job.get("job_city") or (job.get("job_location") or "").split(",", 1)[0]
    city = city.strip().casefold()
    if not city or city in {"anywhere", "india", "unknown"}:
        return False
    return CITY_ALIASES.get(city, city).casefold() not in mentioned


def _location(job: dict) -> str:
    if title_city_conflict(job):
        return "Remote" if job.get("job_is_remote") is True else "Unknown"
    city = job.get("job_city")
    if not city:
        raw = job.get("job_location") or ""
        city = raw.split(",", 1)[0].strip() if raw else None
    if not city or city.casefold() in {"anywhere", "india", "unknown"}:
        city = job.get("job_state")
    if not city or city.casefold() in {"anywhere", "india", "unknown"}:
        return "Remote" if job.get("job_is_remote") is True else "Unknown"
    return CITY_ALIASES.get(city.casefold(), city)[:100]


def _work_mode(job: dict) -> str:
    arrangement = (job.get("work_arrangement") or "").casefold()
    if "hybrid" in arrangement:
        return "hybrid"
    if "remote" in arrangement:
        return "remote"
    if "onsite" in arrangement or "on-site" in arrangement:
        return "onsite"
    if job.get("job_is_remote") is True:
        return "remote"
    return "unknown"


def _skills(job: dict) -> list[str]:
    seen = set()
    result = []
    for skill in (job.get("required_technologies") or []) + (
        job.get("preferred_technologies") or []
    ):
        name = skill.strip()
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            result.append(name)
    evidence = " ".join(
        filter(None, (job.get("job_title"), job.get("job_description")))
    )
    for name, pattern in TECHNOLOGY_PATTERNS:
        if name.casefold() not in seen and re.search(pattern, evidence, re.IGNORECASE):
            seen.add(name.casefold())
            result.append(name)
    return result[:30]


def _content_hash(row: dict) -> str:
    content = {
        key: value
        for key, value in row.items()
        if key not in {"content_hash", "imported_at", "observed_at"}
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def job_row(raw: dict, observed_at: datetime) -> tuple[dict | None, str | None]:
    job = sanitize_job(raw)
    source_id = job.get("job_id") or job.get("job_uid")
    title = job.get("job_title")
    company = job.get("employer_name")
    if not source_id or not title or not company:
        return None, "missing_identity"
    if re.search(
        r"\b(bootcamp|course|training program|placement training)\b", title.casefold()
    ):
        return None, "training_ad"
    types = {item.upper() for item in job["job_employment_types"]}
    if job.get("job_employment_type"):
        types.add(job["job_employment_type"].upper())
    if (
        "INTERN" not in types
        and "INTERNSHIP" not in types
        and not re.search(r"\bintern(ship)?\b", title.casefold())
    ):
        return None, "not_internship"
    country_raw = (job.get("job_country") or "").strip().upper()
    country = "IN" if country_raw in {"IN", "IND", "INDIA"} else country_raw or None
    if country and country != "IN":
        return None, "outside_india"
    apply_url = safe_url(job.get("job_apply_link"))
    if not apply_url:
        return None, "missing_apply_link"

    source_hash = hashlib.sha256(source_id.encode("utf-8")).hexdigest()
    posted_at = None
    if job.get("job_posted_at_datetime_utc"):
        try:
            posted_at = parse_utc(job["job_posted_at_datetime_utc"])
            if posted_at > observed_at + timedelta(days=1):
                posted_at = None
        except ValueError:
            pass
    currency = (job.get("job_salary_currency") or "").upper() or None
    period = (job.get("job_salary_period") or "").upper() or None
    min_salary = job.get("job_min_salary")
    stipend = (
        int(min_salary)
        if currency == "INR"
        and period in {"MONTH", "MONTHLY"}
        and min_salary is not None
        and min_salary <= 1_000_000
        else None
    )
    skills = _skills(job)
    row = {
        "id": f"jsearch-{source_hash[:32]}",
        "title": title,
        "company": company,
        "description": job.get("job_description")
        or "Description not provided by the source. Open the listing before applying.",
        "skills": skills,
        "skill_text": " ".join(skills),
        "location": _location(job),
        "work_mode": _work_mode(job),
        "role": _role(title),
        "eligible_countries": None,
        "duration_months": None,
        "stipend_monthly_inr": stipend,
        "graduation_years": None,
        "status": "unknown",
        "is_internship": True,
        "synthetic": False,
        "url": apply_url,
        "source_provider": PROVIDER,
        "source_id": source_id,
        "source_id_hash": source_hash,
        "source_publisher": job.get("job_publisher"),
        "source_country": country,
        "source_url": safe_url(job.get("job_google_link")),
        "posted_at": posted_at,
        "observed_at": observed_at,
        "salary_currency": currency[:3] if currency else None,
        "salary_period": period[:20] if period else None,
        "imported_at": observed_at,
    }
    row["content_hash"] = _content_hash(row)
    return row, None


def import_snapshot(path: Path) -> dict:
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(snapshot, dict)
        or snapshot.get("schema_version") != 1
        or snapshot.get("provider") != PROVIDER
        or not isinstance(snapshot.get("jobs"), list)
    ):
        raise ValueError("Expected a private JSearch snapshot (schema version 1)")
    observed_at = parse_utc(snapshot["fetched_at"])
    summary = {
        "read": len(snapshot["jobs"]),
        "accepted": 0,
        "changed": 0,
        "skipped": {},
        "errors": [],
    }
    seen_source_ids = set()
    seen_target_ids = set()
    with engine.connect() as connection:
        existing_urls = {
            canonical_url(url): {
                "id": job_id,
                "title": title,
                "company": company,
                "source_id": source_id,
                "source_id_hash": source_id_hash,
            }
            for job_id, url, title, company, source_id, source_id_hash in connection.execute(
                select(
                    Job.id,
                    Job.url,
                    Job.title,
                    Job.company,
                    Job.source_id,
                    Job.source_id_hash,
                ).where(Job.source_provider == PROVIDER)
            )
            if canonical_url(url)
        }
    for index, raw in enumerate(snapshot["jobs"]):
        try:
            if not isinstance(raw, dict):
                raise ValueError("Job record is not an object")
            row, reason = job_row(raw, observed_at)
            if reason:
                summary["skipped"][reason] = summary["skipped"].get(reason, 0) + 1
                continue
            source_key = row["id"]
            if source_key in seen_source_ids:
                summary["skipped"]["duplicate_source_id"] = (
                    summary["skipped"].get("duplicate_source_id", 0) + 1
                )
                continue
            seen_source_ids.add(source_key)
            url_key = canonical_url(row["url"])
            existing_url_job = existing_urls.get(url_key)
            if existing_url_job is not None and existing_url_job["id"] != row["id"]:
                same_listing = (
                    existing_url_job["title"].strip().casefold()
                    == row["title"].strip().casefold()
                    and existing_url_job["company"].strip().casefold()
                    == row["company"].strip().casefold()
                )
                if not same_listing:
                    summary["skipped"]["duplicate_apply_url"] = (
                        summary["skipped"].get("duplicate_apply_url", 0) + 1
                    )
                    continue
                # JSearch can rotate its source ID for the same listing URL.
                # Keep the original primary key so saved jobs stay attached.
                row["id"] = existing_url_job["id"]
                row["source_id"] = existing_url_job["source_id"]
                row["source_id_hash"] = existing_url_job["source_id_hash"]
                row["content_hash"] = _content_hash(row)
            if row["id"] in seen_target_ids:
                summary["skipped"]["duplicate_apply_url"] = (
                    summary["skipped"].get("duplicate_apply_url", 0) + 1
                )
                continue
            seen_target_ids.add(row["id"])
            statement = insert(Job).values(**row)
            update_fields = {key: statement.excluded[key] for key in row if key != "id"}
            newer = or_(Job.observed_at.is_(None), Job.observed_at <= observed_at)
            changed = statement.on_conflict_do_update(
                index_elements=[Job.id],
                set_=update_fields,
                where=newer & (Job.content_hash != statement.excluded.content_hash),
            ).returning(Job.id)
            with engine.begin() as connection:
                existing = connection.execute(
                    select(Job.source_id).where(Job.id == row["id"])
                ).scalar_one_or_none()
                if existing is not None and existing != row["source_id"]:
                    raise ValueError("Source identity hash collision")
                did_change = bool(connection.execute(changed).scalar_one_or_none())
                connection.execute(
                    update(Job)
                    .where(Job.id == row["id"], newer)
                    .values(observed_at=observed_at)
                )
            summary["accepted"] += 1
            summary["changed"] += int(did_change)
            if url_key:
                existing_urls[url_key] = row
        except Exception as error:
            summary["errors"].append({"record": index, "error": type(error).__name__})
    summary["unchanged"] = summary["accepted"] - summary["changed"]
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    print(json.dumps(import_snapshot(parser.parse_args().snapshot), indent=2))
