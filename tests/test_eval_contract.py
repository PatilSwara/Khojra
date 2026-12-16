import json

import pytest
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.schemas import ProfileInput
from eval.blind import LABELS, freeze
from eval.compare import partial_query, retrieve_for_eval


def test_full_grades_keep_zeros_and_excluded_listings_out_of_sparse_export():
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    rows = [
        ("new", job, 3 if status == "incompatible" else 0)
        for job, status in labels["expected_eligibility"].items()
    ]
    queries = {"new": "test query"}
    assert (
        freeze(queries, rows, "test author", "test judge")["queries"][0]["grades"] == {}
    )
    with pytest.raises(ValueError):
        freeze(queries, rows[:-1], "test author", "test judge")


def test_keyword_fallback_only_relaxes_positive_zero_hit_queries():
    profile = ProfileInput.model_validate(
        json.loads(LABELS.read_text(encoding="utf-8"))["profile"]
    )
    with Session(engine) as db:

        def ids(term, mode):
            return [item.job.id for item in retrieve_for_eval(db, profile, term, mode)]

        assert ids("Java", "keyword_fallback") == ids("Java", "keyword")
        assert not ids("Java nonexistentword", "keyword")
        assert "fixture-007" in ids("Java nonexistentword", "keyword_fallback")
        assert not ids("nonexistentword", "keyword_fallback")
    assert partial_query("Java -Python") is None
    assert partial_query('"Java services"') is None
