"""Stage 3 behavior against the offline PostgreSQL fixture corpus."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


def browser() -> TestClient:
    client = TestClient(app)
    response = client.post("/api/session")
    assert response.status_code == 200, response.text
    assert response.json() == {"mode": "anonymous-local-demo"}
    return client


def profile(**changes) -> dict:
    return {
        "skills": [],
        "graduation_year": 2028,
        "country_code": "IN",
        "preferred_roles": [],
        "preferred_locations": [],
        "preferred_work_modes": [],
        "max_duration_months": None,
        "min_stipend_monthly_inr": None,
        "hard_constraints": {
            "duration": False,
            "stipend": False,
            "location": False,
            "work_mode": False,
        },
        **changes,
    }


def put_profile(client: TestClient, body: dict):
    result = client.put("/api/profile", json=body)
    assert result.status_code == 200, result.text
    return result.json()


def matches(client: TestClient, **params):
    result = client.get("/api/matches", params=params)
    assert result.status_code == 200, result.text
    return result.json()


def item_ids(data):
    return {item["job"]["id"] for item in data["items"]}


def test_session_reused_and_profile_persisted():
    client = browser()
    token = client.cookies.get("khojra_session")
    assert token
    initial = client.get("/api/profile").json()
    assert initial["skills"] == []
    assert initial["country_code"] == "IN"
    put_profile(client, profile(skills=["Python", "SQL"], preferred_roles=["backend"]))
    assert client.post("/api/session").status_code == 200
    assert client.cookies.get("khojra_session") == token
    assert client.get("/api/profile").json()["skills"] == ["Python", "SQL"]


def test_hard_employer_rules_and_duration_exclude_conflicts():
    client = browser()
    put_profile(
        client,
        profile(
            skills=["Python"],
            max_duration_months=3,
            hard_constraints={
                "duration": True,
                "stipend": False,
                "location": False,
                "work_mode": False,
            },
        ),
    )
    ids = item_ids(matches(client, q="Python", page_size=50))
    assert "fixture-001" in ids
    assert "fixture-002" not in ids  # six months
    assert "fixture-003" not in ids  # US-only remote
    assert "fixture-005" not in ids  # graduation year 2026 only
    assert "fixture-006" not in ids  # closed
    assert "fixture-009" not in ids  # not an internship


def test_unknown_is_visible_until_strict():
    client = browser()
    put_profile(
        client,
        profile(
            skills=["SQL"],
            max_duration_months=3,
            min_stipend_monthly_inr=15000,
            hard_constraints={
                "duration": True,
                "stipend": True,
                "location": False,
                "work_mode": False,
            },
        ),
    )
    loose = matches(client, q="SQL", page_size=50)
    unknown = next(
        item for item in loose["items"] if item["job"]["id"] == "fixture-004"
    )
    assert unknown["eligibility"]["status"] == "unknown"
    assert {
        check["field"]
        for check in unknown["eligibility"]["checks"]
        if check["status"] == "unknown"
    } >= {"duration_months", "stipend_monthly_inr"}
    assert "fixture-004" not in item_ids(
        matches(client, q="SQL", strict=True, page_size=50)
    )


def test_location_and_work_mode_remain_distinct():
    client = browser()
    put_profile(
        client,
        profile(
            preferred_locations=["Bengaluru"],
            preferred_work_modes=["remote", "hybrid"],
            hard_constraints={
                "duration": False,
                "stipend": False,
                "location": True,
                "work_mode": True,
            },
        ),
    )
    data = matches(client, page_size=50)
    remote = next(item for item in data["items"] if item["job"]["id"] == "fixture-014")
    checks = {
        check["field"]: check["status"] for check in remote["eligibility"]["checks"]
    }
    assert checks["work_mode"] == "compatible"
    assert checks["location"] == "unknown"
    assert remote["eligibility"]["status"] == "unknown"
    assert "fixture-014" not in item_ids(matches(client, strict=True, page_size=50))


def test_hard_toggle_requires_a_value():
    client = browser()
    invalid = profile(
        hard_constraints={
            "duration": True,
            "stipend": False,
            "location": False,
            "work_mode": False,
        }
    )
    assert client.put("/api/profile", json=invalid).status_code == 422
    assert client.get("/api/profile").json()["max_duration_months"] is None


def test_relative_ranking_and_evidence():
    client = browser()
    put_profile(
        client,
        profile(
            skills=["Python", "SQL"],
            preferred_roles=["backend"],
            preferred_locations=["Bengaluru"],
            preferred_work_modes=["hybrid"],
            max_duration_months=3,
            min_stipend_monthly_inr=15000,
        ),
    )
    data = matches(client, q="Python", page_size=50)
    assert data["items"][0]["job"]["id"] == "fixture-001"
    assert "not a hiring probability" in data["score_note"]
    for item in data["items"]:
        ranking = item["ranking"]
        assert 0 <= ranking["score"] <= 100
        assert ranking["score"] == pytest.approx(
            sum(ranking["components"].values()), abs=0.011
        )
        assert all(
            reason["evidence_field"] in item["job"] for reason in item["reasons"]
        )
    first = data["items"][0]
    assert any("Python" in reason["text"] for reason in first["reasons"])


def test_java_does_not_match_javascript():
    client = browser()
    put_profile(client, profile(skills=["Java"]))
    data = matches(client, q="Java", page_size=50)
    assert item_ids(data) == {"fixture-007"}
    assert data["items"][0]["ranking"]["components"]["skills"] > 0


def test_saved_closed_job_and_cookie_ownership():
    one, two = browser(), browser()
    assert one.put("/api/saved-jobs/fixture-006").status_code == 200
    saved = one.get("/api/saved-jobs").json()["items"]
    assert saved[0]["id"] == "fixture-006"
    assert saved[0]["status"] == "closed"
    assert two.get("/api/saved-jobs").json()["items"] == []
    assert two.delete("/api/saved-jobs/fixture-006").status_code == 200
    assert one.get("/api/saved-jobs").json()["items"][0]["id"] == "fixture-006"
    assert one.put("/api/saved-jobs/not-real").status_code == 404
    assert one.delete("/api/saved-jobs/fixture-006").json()["saved"] is False
    assert one.get("/api/saved-jobs").json()["items"] == []


def test_origin_guard_and_session_required():
    unsigned = TestClient(app)
    assert unsigned.get("/api/profile").status_code == 401
    assert unsigned.get("/api/matches").status_code == 401
    assert unsigned.get("/api/saved-jobs").status_code == 401
    assert (
        unsigned.post(
            "/api/session", headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    client = browser()
    assert (
        client.put(
            "/api/profile", json=profile(), headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/saved-jobs/fixture-001", headers={"Sec-Fetch-Site": "cross-site"}
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/profile", json=profile(), headers={"Origin": "http://127.0.0.1:5173"}
        ).status_code
        == 200
    )


def test_baseline_remains_public_and_unchanged():
    client = TestClient(app)
    response = client.get("/api/search", params={"q": "Java"})
    assert response.status_code == 200
    assert response.json()["mode"] == "keyword"
    assert {job["id"] for job in response.json()["items"]} == {"fixture-007"}


def test_keyword_component_uses_only_eligible_candidates(tmp_path):
    import json
    from sqlalchemy import delete, func, select
    from backend.app.db import engine
    from backend.app.import_fixtures import import_file
    from backend.app.models import Job

    client = browser()
    put_profile(client, profile(skills=["Python"]))
    source = json.loads(
        (
            __import__("pathlib").Path(__file__).resolve().parents[1]
            / "data/synthetic_jobs.json"
        ).read_text()
    )
    high_rank = source[0].copy()
    high_rank.update(
        id="fixture-high-rank-us",
        title="Python Python Python Python Python internship",
        description="Python Python Python Python Python services",
        eligible_countries=["US"],
        url="https://example.invalid/jobs/high-rank-us",
    )
    path = tmp_path / "high-rank.json"
    path.write_text(json.dumps([high_rank]))
    assert import_file(path)["changed"] == 1
    try:
        rank = func.ts_rank_cd(
            Job.search_document, func.websearch_to_tsquery("english", "Python")
        )
        with engine.connect() as connection:
            scores = dict(
                connection.execute(
                    select(Job.id, rank).where(
                        Job.id.in_(["fixture-001", "fixture-high-rank-us"])
                    )
                ).all()
            )
        assert scores["fixture-high-rank-us"] > scores["fixture-001"]
        data = matches(client, q="Python", page_size=50)
        assert "fixture-high-rank-us" not in item_ids(data)
        assert (
            max(item["ranking"]["components"]["keyword"] for item in data["items"])
            == 30.0
        )
    finally:
        with engine.begin() as connection:
            connection.execute(delete(Job).where(Job.id == "fixture-high-rank-us"))
