"""Validate full human grades and export the sparse, profile-eligible judgments."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data/synthetic_jobs.json"
LABELS = ROOT / "eval/labels.json"
RUBRIC = "0 unrelated or contradicts a need, 1 tangential, 2 useful partial match, 3 close match"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(queries, rows, author, judge):
    if not author or not judge:
        raise ValueError("Fill in both the query author and the grader")
    if not queries or len({term.casefold() for term in queries.values()}) != len(
        queries
    ):
        raise ValueError("Supply distinct, nonempty queries")
    reference = json.loads(LABELS.read_text(encoding="utf-8"))["expected_eligibility"]
    full = {slot: {} for slot in queries}
    for slot, job, grade in rows:
        if slot not in queries:
            if grade is not None:
                raise ValueError(f"Grade supplied for unused query slot {slot}")
            continue
        if job not in reference or job in full[slot]:
            raise ValueError(f"Invalid or duplicate listing {job} in {slot}")
        if str(grade).strip() not in {"0", "1", "2", "3"}:
            raise ValueError(f"Enter a 0–3 grade for {slot}/{job}")
        full[slot][job] = int(str(grade).strip())
    result = []
    for slot, grades in full.items():
        if set(grades) != set(reference):
            raise ValueError(f"Missing listing judgments for {slot}")
        sparse = {
            job: grade
            for job, grade in grades.items()
            if grade > 0 and reference[job] != "incompatible"
        }
        result.append({"id": slot, "query": queries[slot], "grades": sparse})
    return {
        "author": author,
        "judge": judge,
        "rubric": RUBRIC,
        "queries": result,
        "fixture_sha256": digest(FIXTURES),
        "reference_sha256": digest(LABELS),
    }
