"""Stage 6 contracts with fake provider pages; never contact JSearch."""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
import requests
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app import live_audit, live_report
from backend.app.db import engine
from backend.app.jsearch import (
    ProviderSchemaError,
    clean_text,
    planned_pages,
    sanitize_response,
)
from backend.app.live_import import import_snapshot
from backend.app.main import app
from backend.app.models import ApiUsage, Job

SETTINGS = {
    "KHOJRA_ALLOW_JSEARCH_AUDIT": "true",
    "KHOJRA_DEVELOPMENT_CREDIT_CAP": "20",
    "JSEARCH_API_KEY": "fake-test-key",
}
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def clean_live_rows(monkeypatch):
    # Keep fake captures away from private real snapshots, even with the same plan key.
    snapshots = ROOT / "local_data" / "pytest-jsearch-snapshots" / uuid4().hex
    monkeypatch.setattr(live_audit, "SNAPSHOTS", snapshots)
    monkeypatch.setattr(live_report, "SNAPSHOTS", snapshots)
    with Session(engine) as db:
        db.execute(delete(ApiUsage))
        db.execute(delete(Job).where(Job.synthetic.is_(False)))
        db.commit()
    yield
    with Session(engine) as db:
        db.execute(delete(ApiUsage))
        db.execute(delete(Job).where(Job.synthetic.is_(False)))
        db.commit()
    if snapshots.exists():
        for path in snapshots.iterdir():
            path.unlink()
        snapshots.rmdir()


def sample_job(identifier="one", url="https://careers.example/jobs/one"):
    return {
        "job_id": identifier,
        "job_title": "Kafka Backend Intern",
        "employer_name": "Test Company",
        "job_employment_type": "INTERN",
        "job_description": "<b>Build Kafka APIs</b> with Python. Write to test@example.com",
        "job_city": "Bangalore",
        "job_country": "India",
        "job_apply_link": url,
        "job_publisher": "Test publisher",
        "job_posted_at_datetime_utc": "2026-12-01T00:00:00Z",
        "job_salary_currency": "INR",
        "job_salary_period": "MONTH",
        "job_min_salary": 15000,
        "required_technologies": ["Python", "Kafka"],
        "secret_field": "must not be stored",
    }


class FakeResponse:
    def __init__(self, jobs=None, status=200, payload=None):
        self.status_code = status
        self._payload = (
            payload if payload is not None else {"data": {"jobs": jobs or []}}
        )

    def json(self):
        return self._payload


def test_page_plan_and_sanitizer():
    pages = planned_pages()
    assert len(pages) == 8
    assert len({page["plan_key"] for page in pages}) == 8
    assert all(page["params"]["num_pages"] == 1 for page in pages)
    assert all(page["params"]["country"] == "in" for page in pages)
    with pytest.raises(ValueError):
        planned_pages(2, "final-smoke")
    with pytest.raises(ProviderSchemaError):
        sanitize_response({"data": {}}, query="test", params={})
    snapshot = sanitize_response(
        {"data": {"jobs": [sample_job()]}}, query="test", params={}
    )
    assert "secret_field" not in snapshot["jobs"][0]
    assert "<b>" not in snapshot["jobs"][0]["job_description"]
    assert "test@example.com" not in snapshot["jobs"][0]["job_description"]
    assert (
        clean_text("Software Engineer Intern \ufffd Node.js", 100)
        == "Software Engineer Intern Node.js"
    )


def test_snapshot_capture_preserves_existing_evidence():
    page = planned_pages(1)[0]
    path, digest = live_audit.save_snapshot(page, {"marker": "first"})
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        live_audit.save_snapshot(page, {"marker": "second"})
    assert path.read_bytes() == original
    assert hashlib.sha256(original).hexdigest() == digest


def test_text_skill_mentions_keep_java_separate_from_javascript():
    from backend.app.live_import import job_row

    raw = {
        **sample_job(),
        "required_technologies": [],
        "job_title": "ReactJS Development Internship",
        "job_description": "Build JavaScript and ReactJS interfaces with PostgreSQL. Use C++17 tools.",
    }
    row, reason = job_row(raw, datetime.now(timezone.utc))
    assert reason is None
    assert row["role"] == "frontend"
    assert {"JavaScript", "React", "PostgreSQL", "C++"} <= set(row["skills"])
    assert "Java" not in row["skills"]


def test_anywhere_without_remote_evidence_is_unknown_location():
    from backend.app.live_import import job_row

    raw = {**sample_job(), "job_city": "Anywhere", "job_state": "India"}
    row, reason = job_row(raw, datetime.now(timezone.utc))
    assert reason is None
    assert row["location"] == "Unknown"


def test_conflicting_title_and_city_stay_unknown():
    from backend.app.live_import import job_row, title_city_conflict

    raw = {
        **sample_job(),
        "job_title": "Data Science Internship in Pune",
        "job_city": "Udalguri",
    }
    assert title_city_conflict(raw)
    row, reason = job_row(raw, datetime.now(timezone.utc))
    assert reason is None
    assert row["location"] == "Unknown"
    raw["job_title"] = "Data Science Internship in Bangalore"
    raw["job_city"] = "Bengaluru"
    assert not title_city_conflict(raw)


def test_dry_run_and_disabled_execution_never_call_provider():
    assert live_audit.dry_run(2, "audit", {})["provider_calls"] == 0
    with pytest.raises(RuntimeError, match="No captured audit pages"):
        live_report.write_report()

    def forbidden(*args, **kwargs):
        raise AssertionError("Provider transport was called")

    with pytest.raises(RuntimeError, match="KHOJRA_ALLOW_JSEARCH_AUDIT"):
        live_audit.execute_audit(
            1,
            "audit",
            {**SETTINGS, "KHOJRA_ALLOW_JSEARCH_AUDIT": "false"},
            transport=forbidden,
        )
    with Session(engine) as db:
        assert live_audit.usage_totals(db) == {"total": 0, "audit": 0}


def test_dry_run_settings_do_not_read_key_variable(monkeypatch):
    monkeypatch.delenv("KHOJRA_ALLOW_JSEARCH_AUDIT", raising=False)
    monkeypatch.setenv("JSEARCH_API_KEY", "fake-test-key")
    monkeypatch.setenv("KHOJRA_DEVELOPMENT_CREDIT_CAP", "5")
    assert live_audit.local_settings() == {"KHOJRA_DEVELOPMENT_CREDIT_CAP": "5"}
    assert (
        live_audit.local_settings(include_key=True)["JSEARCH_API_KEY"]
        == "fake-test-key"
    )


def test_opt_in_env_parser_ignores_unrelated_values():
    values = live_audit.parse_audit_env(
        "# fake test settings\nJSEARCH_API_KEY='fake=key'\n"
        "KHOJRA_ALLOW_JSEARCH_AUDIT=true\nUNRELATED=sensitive\n"
    )
    assert values == {
        "JSEARCH_API_KEY": "fake=key",
        "KHOJRA_ALLOW_JSEARCH_AUDIT": "true",
    }


def test_env_file_flag_requires_explicit_execution(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["live_audit", "--use-env-file"])
    with pytest.raises(SystemExit) as error:
        live_audit.main()
    assert error.value.code == 2


def test_fake_capture_import_and_public_labels(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, *, params, headers, timeout, allow_redirects):
        calls.append((url, params, headers, timeout, allow_redirects))
        return FakeResponse(
            jobs=[
                sample_job(),
                sample_job(
                    "two", "https://careers.example/jobs/one?utm_source=jsearch"
                ),
                {
                    **sample_job("three", "https://careers.example/jobs/three"),
                    "job_country": "US",
                },
                {
                    **sample_job("four", "https://careers.example/jobs/four"),
                    "job_title": "Training course",
                },
            ]
        )

    result = live_audit.execute_audit(1, "audit", SETTINGS, transport=fake_get)
    assert result["provider_calls"] == result["captured"] == 1
    assert result["imported_changed"] == 1
    assert result["import_errors"] == 0
    assert len(calls) == 1
    assert calls[0][2]["x-api-key"] == "fake-test-key"
    assert calls[0][4] is False
    assert (
        live_audit.execute_audit(1, "audit", SETTINGS, transport=fake_get)[
            "skipped_existing"
        ]
        == 1
    )
    assert len(calls) == 1
    with Session(engine) as db:
        row = db.scalar(select(Job).where(Job.synthetic.is_(False)))
        assert row.source_country == "IN"
        assert row.eligible_countries is None
        assert row.work_mode == "unknown"
        assert row.location == "Bengaluru"
        assert row.status == "unknown"
        assert row.stipend_monthly_inr == 15000
        assert row.posted_at is not None and row.observed_at is not None
        assert "test@example.com" not in row.description
        row_id = row.id
    client = TestClient(app)
    response = client.get("/api/search", params={"q": "Kafka"})
    assert response.status_code == 200
    assert response.json()["synthetic"] is False
    public = client.get(f"/api/jobs/{row_id}").json()
    assert public["synthetic"] is False
    assert public["source_publisher"] == "Test publisher"
    assert "source_id" not in public and "source_id_hash" not in public
    assert client.get("/api/health").json()["mode"] == "stored-offline"
    monkeypatch.setattr(live_report, "PRIVATE", tmp_path)
    report = live_report.write_report()
    assert report["provider_calls"] == 0
    assert (tmp_path / "audit-yield.png").exists()
    metrics = json.loads((tmp_path / "audit-results.json").read_text(encoding="utf-8"))
    assert metrics["returned_rows"] == 4
    assert metrics["unique_importable_candidates"] == 1
    assert metrics["completeness"]["structured_skills_stated"] == 1
    assert metrics["per_query"][0]["country_explicit_in"] == 1
    assert metrics["per_query"][0]["remote_flag_true"] == 0


def test_failures_are_charged_once_and_stop_without_retry():
    calls = []

    def quota_response(*args, **kwargs):
        calls.append(1)
        return FakeResponse(status=429)

    result = live_audit.execute_audit(3, "audit", SETTINGS, transport=quota_response)
    assert result["provider_calls"] == 1
    assert result["stopped_reason"] == "ProviderHTTPError"
    assert result["ledger_credits"] == {"total": 1, "audit": 1}
    assert len(calls) == 1
    again = live_audit.execute_audit(1, "audit", SETTINGS, transport=quota_response)
    assert again["skipped_existing"] == 1
    assert len(calls) == 1
    with Session(engine) as db:
        usage = db.scalar(select(ApiUsage))
        assert usage.status == "failed" and usage.http_status == 429


def test_timeout_charged_and_total_cap_enforced():
    def timeout(*args, **kwargs):
        raise requests.Timeout("fake timeout")

    failed = live_audit.execute_audit(1, "audit", SETTINGS, transport=timeout)
    assert failed["ledger_credits"]["total"] == 1
    assert failed["stopped_reason"] == "Timeout"
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(1)
        return FakeResponse()

    capped = live_audit.execute_audit(
        2,
        "audit",
        {**SETTINGS, "KHOJRA_DEVELOPMENT_CREDIT_CAP": "1"},
        transport=forbidden,
    )
    assert capped["skipped_existing"] == 1
    assert capped["stopped_reason"] == "Development cap of 1 credits reached"
    assert calls == []


def test_snapshot_replay_is_idempotent_and_partial_page_does_not_expire(tmp_path):
    first = sample_job()
    second = sample_job("second", "https://careers.example/jobs/second")
    path = tmp_path / "test-snapshot.json"

    def write(jobs):
        path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "provider": "jsearch",
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "jobs": jobs,
                }
            ),
            encoding="utf-8",
        )

    write([first, second])
    assert import_snapshot(path)["changed"] == 2
    assert import_snapshot(path)["changed"] == 0
    write([{**first, "job_description": "Changed Kafka description"}])
    assert import_snapshot(path)["changed"] == 1
    with Session(engine) as db:
        rows = db.scalars(select(Job).where(Job.synthetic.is_(False))).all()
        assert len(rows) == 2
        assert all(row.status == "unknown" for row in rows)
        assert any("Changed Kafka" in row.description for row in rows)


def test_rotated_source_id_same_listing_url_refreshes_without_changing_job_id(tmp_path):
    path = tmp_path / "rotated-id.json"

    def replay(job):
        path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "provider": "jsearch",
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "jobs": [job],
                }
            ),
            encoding="utf-8",
        )
        return import_snapshot(path)

    first = sample_job("original")
    assert replay(first)["changed"] == 1
    with Session(engine) as db:
        original_id = db.scalar(select(Job.id).where(Job.synthetic.is_(False)))

    rotated = {
        **first,
        "job_id": "rotated",
        "job_description": "Build Kafka APIs with Python and PostgreSQL.",
    }
    result = replay(rotated)
    assert result["changed"] == 1
    assert result["errors"] == []
    with Session(engine) as db:
        rows = db.scalars(select(Job).where(Job.synthetic.is_(False))).all()
        assert len(rows) == 1
        assert rows[0].id == original_id
        assert rows[0].source_id == "original"
        assert "PostgreSQL" in rows[0].skills
        assert "PostgreSQL" in rows[0].description
    assert replay(rotated)["changed"] == 0


def test_report_p95_is_not_lower_than_p50_with_two_calls():
    from backend.app.live_report import measured_metrics

    with Session(engine) as db:
        for i, latency in enumerate([100, 200]):
            db.add(
                ApiUsage(
                    id=uuid4(),
                    provider="jsearch",
                    purpose="audit",
                    plan_key=f"latency-{i}",
                    query="fake",
                    credits_reserved=1,
                    status="failed",
                    created_at=datetime.now(timezone.utc),
                    latency_ms=latency,
                )
            )
        db.commit()
    result = measured_metrics()
    assert result["latency_ms_p50"] == 150
    assert result["latency_ms_p95"] == 200
