"""One-page JSearch requests and a private, minimal replay format."""

import hashlib
import html
import ipaddress
import json
import math
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

PROVIDER = "jsearch"
ENDPOINT = "https://api.openwebninja.com/jsearch/search-v2"
# v1's saved page was overwritten by an offline test before test storage was isolated.
# v2 uses new plan keys so the lost page can be recaptured without altering its ledger row.
PLAN_VERSION = "india-internships-v2"
AUDIT_QUERIES = (
    ("software-india", "software engineering internship in India", False),
    ("backend-bengaluru", "backend developer internship in Bengaluru India", False),
    ("frontend-bengaluru", "frontend developer internship in Bengaluru India", False),
    ("ai-india", "AI ML internship in India", False),
    ("data-india", "data science internship in India", False),
    ("qa-india", "QA automation internship in India", False),
    ("software-gurugram", "software engineering internship in Gurugram India", False),
    ("remote-india", "remote software engineering internship in India", True),
)
JOB_FIELDS = (
    "job_id",
    "job_uid",
    "job_title",
    "employer_name",
    "job_publisher",
    "job_apply_link",
    "job_google_link",
    "job_description",
    "job_employment_type",
    "job_employment_types",
    "job_is_remote",
    "work_arrangement",
    "job_posted_at_datetime_utc",
    "job_location",
    "job_city",
    "job_state",
    "job_country",
    "job_min_salary",
    "job_max_salary",
    "job_salary_period",
    "job_salary_currency",
    "required_technologies",
    "preferred_technologies",
)
TEXT_LIMITS = {
    "job_id": 4096,
    "job_uid": 512,
    "job_title": 250,
    "employer_name": 200,
    "job_publisher": 120,
    "job_description": 12000,
    "job_employment_type": 80,
    "work_arrangement": 40,
    "job_posted_at_datetime_utc": 60,
    "job_location": 250,
    "job_city": 100,
    "job_state": 100,
    "job_country": 10,
    "job_salary_period": 30,
    "job_salary_currency": 10,
}
URL_FIELDS = {"job_apply_link", "job_google_link"}
LIST_FIELDS = {
    "job_employment_types",
    "required_technologies",
    "preferred_technologies",
}


class ProviderSchemaError(RuntimeError):
    pass


class ProviderHTTPError(RuntimeError):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"JSearch returned HTTP {status}")


def planned_pages(
    limit: int = len(AUDIT_QUERIES), purpose: str = "audit"
) -> list[dict]:
    if not 1 <= limit <= len(AUDIT_QUERIES):
        raise ValueError(f"Choose 1 to {len(AUDIT_QUERIES)} audit queries")
    if purpose not in {"audit", "final-smoke"}:
        raise ValueError("Purpose must be audit or final-smoke")
    if purpose == "final-smoke" and limit != 1:
        raise ValueError("Final smoke is limited to one query")
    pages = []
    for name, query, remote in AUDIT_QUERIES[:limit]:
        params = {
            "query": query,
            "country": "in",
            "language": "en",
            "employment_types": "INTERN",
            "date_posted": "month",
            "num_pages": 1,
        }
        if remote:
            params["work_from_home"] = "true"
        plan_key = hashlib.sha256(
            json.dumps(
                [PLAN_VERSION, PROVIDER, purpose, params],
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        pages.append(
            {"name": name, "params": params, "plan_key": plan_key, "credits": 1}
        )
    return pages


def clean_text(value, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    plain = html.unescape(re.sub(r"<[^>]*>", " ", value))
    plain = plain.replace("\ufffd", " ")
    plain = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", plain)
    plain = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[email removed]", plain)
    return " ".join(plain.split())[:limit].strip() or None


def safe_url(value) -> str | None:
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").lower()
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username
            or parsed.password
            or host == "localhost"
            or host.endswith((".local", ".invalid"))
        ):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            pass
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
    except ValueError:
        return None


def canonical_url(value: str | None) -> str | None:
    """Collapse only obvious tracking differences; preserve functional query keys."""
    url = safe_url(value)
    if not url:
        return None
    parsed = urlsplit(url)
    kept = [
        (key, val)
        for key, val in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/"),
            urlencode(kept),
            "",
        )
    )


def _nonnegative_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def sanitize_job(raw: dict) -> dict:
    result = {}
    for field in JOB_FIELDS:
        value = raw.get(field)
        if field in URL_FIELDS:
            result[field] = safe_url(value)
        elif field in LIST_FIELDS:
            result[field] = (
                [text for item in value[:30] if (text := clean_text(item, 80))]
                if isinstance(value, list)
                else []
            )
        elif field == "job_is_remote":
            result[field] = value if isinstance(value, bool) else None
        elif field in {"job_min_salary", "job_max_salary"}:
            result[field] = _nonnegative_number(value)
        else:
            result[field] = clean_text(value, TEXT_LIMITS[field])
    return result


def sanitize_response(payload: dict, *, query: str, params: dict) -> dict:
    data = payload.get("data") if isinstance(payload, dict) else None
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list):
        raise ProviderSchemaError("JSearch response does not contain data.jobs[]")
    if len(jobs) > 100:
        raise ProviderSchemaError("JSearch returned an unexpectedly large page")
    if not all(isinstance(job, dict) for job in jobs):
        raise ProviderSchemaError("JSearch returned a non-object job")
    return {
        "schema_version": 1,
        "provider": PROVIDER,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "params": params,
        "result_count": len(jobs),
        "next_cursor_available": bool(data.get("cursor")),
        "jobs": [sanitize_job(job) for job in jobs],
    }


def fetch_page(params: dict, key: str, transport=None):
    """Make exactly one request. The caller reserves its one credit first."""
    send = transport or requests.get
    response = send(
        ENDPOINT,
        params=params,
        headers={"x-api-key": key, "Accept": "application/json"},
        timeout=(5, 20),
        allow_redirects=False,
    )
    if response.status_code != 200:
        raise ProviderHTTPError(response.status_code)
    try:
        payload = response.json()
    except ValueError as error:
        raise ProviderSchemaError("JSearch returned invalid JSON") from error
    return sanitize_response(payload, query=params["query"], params=params)
