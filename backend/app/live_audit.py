"""Explicit, quota-bounded JSearch audit; dry-run unless --execute is given."""

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import requests
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.jsearch import (
    PROVIDER,
    ProviderHTTPError,
    ProviderSchemaError,
    fetch_page,
    planned_pages,
)
from backend.app.live_import import import_snapshot
from backend.app.models import ApiUsage

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOTS = ROOT / "local_data" / "jsearch" / "snapshots"
TOTAL_CAP = 20
AUDIT_CAP = 10
ADVISORY_LOCK = 0x4B484F4A


class BudgetExceeded(RuntimeError):
    pass


def local_settings(*, include_key: bool = False) -> dict[str, str]:
    """Read only process variables; dry runs do not even read the key variable."""
    names = ["KHOJRA_ALLOW_JSEARCH_AUDIT", "KHOJRA_DEVELOPMENT_CREDIT_CAP"]
    if include_key:
        names.append("JSEARCH_API_KEY")
    return {name: os.environ[name] for name in names if name in os.environ}


def parse_audit_env(contents: str) -> dict[str, str]:
    """Parse only audit variables from a user-supplied local file."""
    names = {
        "JSEARCH_API_KEY",
        "KHOJRA_ALLOW_JSEARCH_AUDIT",
        "KHOJRA_DEVELOPMENT_CREDIT_CAP",
    }
    values = {}
    for line in contents.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name not in names:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[name] = value
    return values


def development_cap(settings: dict[str, str]) -> int:
    cap = int(settings.get("KHOJRA_DEVELOPMENT_CREDIT_CAP", str(TOTAL_CAP)))
    if not 1 <= cap <= TOTAL_CAP:
        raise ValueError(f"Development credit cap must be 1 to {TOTAL_CAP}")
    return cap


def usage_totals(db: Session) -> dict[str, int]:
    total = db.scalar(
        select(func.coalesce(func.sum(ApiUsage.credits_reserved), 0)).where(
            ApiUsage.provider == PROVIDER
        )
    )
    audit = db.scalar(
        select(func.coalesce(func.sum(ApiUsage.credits_reserved), 0)).where(
            ApiUsage.provider == PROVIDER, ApiUsage.purpose == "audit"
        )
    )
    return {"total": int(total), "audit": int(audit)}


def reserve_page(page: dict, purpose: str, cap: int) -> UUID | None:
    """Serialize reservations across CLI processes before any provider request."""
    with Session(engine) as db:
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADVISORY_LOCK})
        existing = db.scalar(
            select(ApiUsage).where(ApiUsage.plan_key == page["plan_key"])
        )
        if existing:
            db.commit()
            return None
        used = usage_totals(db)
        if used["total"] + 1 > cap:
            raise BudgetExceeded(f"Development cap of {cap} credits reached")
        if purpose == "audit" and used["audit"] + 1 > AUDIT_CAP:
            raise BudgetExceeded(f"Audit cap of {AUDIT_CAP} credits reached")
        usage_id = uuid4()
        usage = ApiUsage(
            id=usage_id,
            provider=PROVIDER,
            purpose=purpose,
            plan_key=page["plan_key"],
            query=page["params"]["query"],
            credits_reserved=1,
            status="reserved",
            created_at=datetime.now(timezone.utc),
        )
        db.add(usage)
        db.commit()
        return usage_id


def finish_page(
    usage_id,
    *,
    status: str,
    latency_ms: int,
    http_status: int | None = None,
    result_count: int | None = None,
    snapshot_path: str | None = None,
    snapshot_sha256: str | None = None,
    failure_code: str | None = None,
) -> None:
    with Session(engine) as db:
        usage = db.get(ApiUsage, usage_id)
        if usage is None:
            raise RuntimeError("Reserved API usage row is missing")
        usage.status = status
        usage.completed_at = datetime.now(timezone.utc)
        usage.latency_ms = latency_ms
        usage.http_status = http_status
        usage.result_count = result_count
        usage.snapshot_path = snapshot_path
        usage.snapshot_sha256 = snapshot_sha256
        usage.failure_code = failure_code
        db.commit()


def save_snapshot(page: dict, snapshot: dict) -> tuple[Path, str]:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    path = SNAPSHOTS / f"{page['plan_key']}.json"
    payload = json.dumps(snapshot, ensure_ascii=False, indent=2).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    # A plan key is charged once. Never replace evidence from a prior capture,
    # even if a fixture or an interrupted process happens to reuse the key.
    with path.open("xb") as stream:
        stream.write(payload)
    return path, digest


def dry_run(limit: int, purpose: str, settings: dict[str, str] | None = None) -> dict:
    settings = local_settings() if settings is None else settings
    cap = development_cap(settings)
    pages = planned_pages(limit, purpose)
    with Session(engine) as db:
        used = usage_totals(db)
        existing = {
            row.plan_key: row.status
            for row in db.scalars(
                select(ApiUsage).where(
                    ApiUsage.plan_key.in_([p["plan_key"] for p in pages])
                )
            )
        }
    return {
        "execute": False,
        "endpoint": "JSearch /search-v2",
        "purpose": purpose,
        "one_page_per_query": True,
        "page_credit_cost": 1,
        "development_cap": cap,
        "audit_cap": AUDIT_CAP,
        "ledger_credits": used,
        "planned": [
            {
                "name": page["name"],
                "params": page["params"],
                "ledger_status": existing.get(page["plan_key"]),
            }
            for page in pages
        ],
        "provider_calls": 0,
    }


def execute_audit(
    limit: int,
    purpose: str,
    settings: dict[str, str] | None = None,
    transport=None,
) -> dict:
    settings = local_settings(include_key=True) if settings is None else settings
    cap = development_cap(settings)
    if settings.get("KHOJRA_ALLOW_JSEARCH_AUDIT", "false").lower() != "true":
        raise RuntimeError("Set KHOJRA_ALLOW_JSEARCH_AUDIT=true in the calling process")
    key = settings.get("JSEARCH_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "Set JSEARCH_API_KEY in the calling process before live audit"
        )
    result = {
        "purpose": purpose,
        "planned": limit,
        "provider_calls": 0,
        "captured": 0,
        "skipped_existing": 0,
        "imported_changed": 0,
        "import_errors": 0,
        "stopped_reason": None,
    }
    for page in planned_pages(limit, purpose):
        try:
            usage_id = reserve_page(page, purpose, cap)
        except BudgetExceeded as error:
            result["stopped_reason"] = str(error)
            break
        if usage_id is None:
            result["skipped_existing"] += 1
            continue
        result["provider_calls"] += 1
        start = time.monotonic()
        try:
            snapshot = fetch_page(page["params"], key, transport=transport)
            path, digest = save_snapshot(page, snapshot)
            elapsed = round((time.monotonic() - start) * 1000)
            finish_page(
                usage_id,
                status="captured",
                http_status=200,
                latency_ms=elapsed,
                result_count=snapshot["result_count"],
                snapshot_path=str(path.relative_to(ROOT)),
                snapshot_sha256=digest,
            )
            result["captured"] += 1
            imported = import_snapshot(path)
            result["imported_changed"] += imported["changed"]
            result["import_errors"] += len(imported["errors"])
        except (
            ProviderHTTPError,
            ProviderSchemaError,
            requests.RequestException,
            OSError,
        ) as error:
            elapsed = round((time.monotonic() - start) * 1000)
            status = error.status if isinstance(error, ProviderHTTPError) else None
            finish_page(
                usage_id,
                status="failed",
                http_status=status,
                latency_ms=elapsed,
                failure_code=type(error).__name__,
            )
            result["stopped_reason"] = type(error).__name__
            break
    with Session(engine) as db:
        result["ledger_credits"] = usage_totals(db)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute", action="store_true", help="Spend real JSearch credits"
    )
    parser.add_argument("--limit", type=int, default=8, help="First N planned queries")
    parser.add_argument("--purpose", choices=("audit", "final-smoke"), default="audit")
    parser.add_argument(
        "--use-env-file",
        action="store_true",
        help="Read project-root .env only when you run --execute",
    )
    args = parser.parse_args()
    if args.use_env_file and not args.execute:
        parser.error("--use-env-file requires --execute")
    settings = local_settings(include_key=args.execute)
    if args.use_env_file:
        settings = {
            **parse_audit_env((ROOT / ".env").read_text(encoding="utf-8")),
            **settings,
        }
    if args.execute:
        outcome = execute_audit(args.limit, args.purpose, settings)
    else:
        outcome = dry_run(args.limit, args.purpose, settings)
    print(json.dumps(outcome, indent=2))
    if outcome.get("stopped_reason"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
