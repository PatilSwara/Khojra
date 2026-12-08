"""Measured, private JSearch source-yield report from captured pages only."""

import hashlib
import json
import math
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.jsearch import PROVIDER, canonical_url
from backend.app.live_import import job_row, parse_utc, title_city_conflict
from backend.app.models import ApiUsage

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "local_data" / "jsearch"
SNAPSHOTS = PRIVATE / "snapshots"


def _captured_pages() -> tuple[list[tuple[ApiUsage, dict]], list[str], int, list[int]]:
    with Session(engine) as db:
        usages = db.scalars(
            select(ApiUsage)
            .where(ApiUsage.provider == PROVIDER, ApiUsage.purpose == "audit")
            .order_by(ApiUsage.created_at, ApiUsage.id)
        ).all()
        pages = []
        missing = []
        credits = sum(row.credits_reserved for row in usages)
        latencies = [row.latency_ms for row in usages if row.latency_ms is not None]
        for usage in usages:
            if usage.status != "captured" or not usage.snapshot_path:
                continue
            path = (ROOT / usage.snapshot_path).resolve()
            if not path.is_relative_to(SNAPSHOTS.resolve()) or not path.exists():
                missing.append(usage.plan_key)
                continue
            payload = path.read_bytes()
            if hashlib.sha256(payload).hexdigest() != usage.snapshot_sha256:
                missing.append(usage.plan_key)
                continue
            pages.append((usage, json.loads(payload)))
    return pages, missing, credits, latencies


def measured_metrics() -> dict:
    pages, missing, credits, latencies = _captured_pages()
    seen_ids = set()
    seen_urls = set()
    unique_rows = []
    structured_skill_rows = 0
    title_location_conflicts = 0
    outcomes = Counter()
    query_rows = []
    for usage, snapshot in pages:
        observed = parse_utc(snapshot["fetched_at"])
        accepted = 0
        accepted_country = 0
        accepted_remote_flag = 0
        for raw in snapshot["jobs"]:
            source_id = raw.get("job_id") or raw.get("job_uid")
            if source_id and source_id in seen_ids:
                outcomes["duplicate_source_id"] += 1
                continue
            row, reason = job_row(raw, observed)
            if reason:
                outcomes[reason] += 1
                continue
            if source_id:
                seen_ids.add(source_id)
            canonical = canonical_url(row["url"])
            if canonical in seen_urls:
                outcomes["duplicate_apply_url"] += 1
                continue
            if canonical:
                seen_urls.add(canonical)
            accepted += 1
            accepted_country += row["source_country"] == "IN"
            accepted_remote_flag += raw.get("job_is_remote") is True
            unique_rows.append(row)
            title_location_conflicts += title_city_conflict(raw)
            structured_skill_rows += bool(
                raw.get("required_technologies") or raw.get("preferred_technologies")
            )
        query_rows.append(
            {
                "query": usage.query,
                "returned": snapshot["result_count"],
                "new_importable_candidates": accepted,
                "country_explicit_in": accepted_country,
                "remote_flag_true": accepted_remote_flag,
            }
        )
    returned = sum(item["returned"] for item in query_rows)
    same_text = Counter(
        (
            row["company"].strip().casefold(),
            row["title"].strip().casefold(),
            row["description"].strip().casefold(),
        )
        for row in unique_rows
    )
    fields = {
        "country_explicit_in": sum(
            row["source_country"] == "IN" for row in unique_rows
        ),
        "country_not_stated": sum(row["source_country"] is None for row in unique_rows),
        "description_at_least_200_chars": sum(
            len(row["description"]) >= 200 for row in unique_rows
        ),
        "publisher_stated": sum(bool(row["source_publisher"]) for row in unique_rows),
        "posting_date_stated": sum(row["posted_at"] is not None for row in unique_rows),
        "monthly_inr_stipend_structured": sum(
            row["stipend_monthly_inr"] is not None for row in unique_rows
        ),
        "structured_skills_stated": structured_skill_rows,
        "technology_mentions_detected": sum(bool(row["skills"]) for row in unique_rows),
        "title_location_conflicts": title_location_conflicts,
    }
    return {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "captured_pages": len(pages),
        "credits_reserved_including_failures": credits,
        "returned_rows": returned,
        "unique_importable_candidates": len(unique_rows),
        "candidates_per_reserved_credit": (
            round(len(unique_rows) / credits, 2) if credits else None
        ),
        "duplicate_apply_urls_among_unique_ids": outcomes["duplicate_apply_url"],
        "same_company_title_description_repeats": sum(
            max(0, count - 1) for count in same_text.values()
        ),
        "outcomes": dict(outcomes),
        "completeness": fields,
        "latency_ms_p50": round(statistics.median(latencies)) if latencies else None,
        "latency_ms_p95": (
            round(sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1])
            if latencies
            else None
        ),
        "missing_or_changed_snapshots": missing,
        "per_query": query_rows,
        "private_review_links": [
            {
                "title": row["title"],
                "publisher": row["source_publisher"],
                "url": row["url"],
            }
            for row in unique_rows[:20]
        ],
        "limitations": [
            "These are only the first pages of fixed JSearch queries, not India-wide recall.",
            "Importable candidate is a mechanical field check, not human relevance or active-job verification.",
            "An apply URL with valid syntax was not opened or confirmed live.",
            "Country of posting is not proof of applicant eligibility; unknown fields remain unknown.",
        ],
    }


def write_report() -> dict:
    metrics = measured_metrics()
    if not metrics["captured_pages"]:
        raise RuntimeError(
            "No captured audit pages; a measured source report is unavailable"
        )
    PRIVATE.mkdir(parents=True, exist_ok=True)
    (PRIVATE / "audit-results.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    lines = [
        "# Khojra JSearch source audit (private)",
        "",
        f"Measured: {metrics['measured_at']}",
        f"Captured pages: {metrics['captured_pages']}; reserved credits including failures: {metrics['credits_reserved_including_failures']}.",
        f"Missing or changed snapshots: {len(metrics['missing_or_changed_snapshots'])}; their reserved credits remain in the total and their rows are excluded from measured yield.",
        f"Rows returned: {metrics['returned_rows']}; unique importable candidates: {metrics['unique_importable_candidates']}; candidates per reserved credit: {metrics['candidates_per_reserved_credit']}.",
        f"Duplicate application URLs across unique IDs: {metrics['duplicate_apply_urls_among_unique_ids']}.",
        f"Possible repeats with the same company, title and description but different URLs: {metrics['same_company_title_description_repeats']}; these may be separate location openings.",
        f"API latency p50/p95 (ms): {metrics['latency_ms_p50']}/{metrics['latency_ms_p95']}.",
        "",
        "## Per query",
        "",
        "| Query | Returned | New within captured audit | Country field IN | Remote flag true |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in metrics["per_query"]:
        lines.append(
            f"| {row['query']} | {row['returned']} | {row['new_importable_candidates']} | {row['country_explicit_in']} | {row['remote_flag_true']} |"
        )
    lines.append(
        "Country and remote columns count explicit API fields on newly importable candidates; a missing or false remote flag does not prove an on-site role."
    )
    lines += ["", "## Field completeness among importable candidates", ""]
    for name, count in metrics["completeness"].items():
        lines.append(
            f"- {name.replace('_', ' ')}: {count}/{metrics['unique_importable_candidates']}"
        )
    lines += ["", "## Review links (private; not yet verified)", ""]
    for row in metrics["private_review_links"]:
        lines.append(
            f"- {row['title']} — {row['publisher'] or 'publisher unknown'}: {row['url']}"
        )
    lines += ["", "## Limits", ""]
    lines += [f"- {item}" for item in metrics["limitations"]]
    (PRIVATE / "audit-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    names = [row["query"].replace(" internship", "") for row in metrics["per_query"]]
    returned = [row["returned"] for row in metrics["per_query"]]
    accepted = [row["new_importable_candidates"] for row in metrics["per_query"]]
    fig, ax = plt.subplots(figsize=(9, max(4, len(names) * 0.55)))
    y = range(len(names))
    ax.barh(y, accepted, label="New within captured audit", color="#0b7479")
    ax.barh(
        y,
        [total - new for total, new in zip(returned, accepted)],
        left=accepted,
        label="Duplicate or filtered",
        color="#92a6b5",
    )
    ax.set_yticks(list(y), names)
    ax.invert_yaxis()
    ax.set_xlabel("Listings")
    ax.set_title("JSearch first-page yield by query")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(PRIVATE / "audit-yield.png", dpi=150)
    plt.close(fig)
    return {
        "captured_pages": metrics["captured_pages"],
        "credits_reserved": metrics["credits_reserved_including_failures"],
        "report": str(PRIVATE / "audit-report.md"),
        "provider_calls": 0,
    }


if __name__ == "__main__":
    print(json.dumps(write_report(), indent=2))
