"""Run four retrieval methods on an eligible fixture corpus within a read-only transaction."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import statistics
import subprocess
import time

import onnxruntime
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from eval.blind import FIXTURES, LABELS, digest
from eval.run import (
    Job,
    JobEmbedding,
    MODEL_KEY,
    ProfileInput,
    document_hash,
    eligibility,
    embed_query,
    engine,
    ndcg_at_10,
    percentile,
    precision_at_5,
    retrieve,
)
from backend.app.retrieval import personalized_order

MODES = ("keyword", "keyword_fallback", "semantic", "hybrid")


def partial_query(query):
    # Preserve quoted phrases and exclusions before relaxing positive terms.
    if '"' in query or re.search(r"(?:^|\s)-\S", query):
        return None
    terms = [word for word in re.findall(r"\w+", query) if word.casefold() != "or"]
    return " OR ".join(terms) if len(terms) > 1 else None


def retrieve_for_eval(db, profile, query, mode):
    if mode != "keyword_fallback":
        return retrieve(db, profile, query, mode)
    hits = retrieve(db, profile, query, "keyword")
    if hits:
        return hits
    relaxed = partial_query(query)
    return retrieve(db, profile, relaxed, "keyword") if relaxed else hits


def compare(queries, labels, rounds):
    onnxruntime.disable_telemetry_events()
    profile = ProfileInput.model_validate(labels["profile"])
    observations = []
    with Session(engine) as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        jobs = db.scalars(
            select(Job).where(Job.status != "closed", Job.is_internship.is_(True))
        ).all()
        actual = {j.id: eligibility(j, profile)["status"] for j in jobs}
        if actual != labels["expected_eligibility"] or any(
            not j.synthetic for j in jobs
        ):
            raise ValueError("Expected the fixture-only active corpus")
        eligible = {job for job, status in actual.items() if status != "incompatible"}
        vectors = {v.job_id: v for v in db.scalars(select(JobEmbedding)).all()}
        if any(
            j.id not in vectors
            or vectors[j.id].model_key != MODEL_KEY
            or vectors[j.id].content_hash != document_hash(j)
            for j in jobs
        ):
            raise ValueError("Fixture embeddings are missing or stale")
        embed_query("warmup")
        for round_id in range(rounds):
            for index, query in enumerate(queries):
                grades = query["grades"]
                if set(grades) - eligible or any(
                    g not in (1, 2, 3) for g in grades.values()
                ):
                    raise ValueError(
                        f"Invalid sparse eligible grades for {query['id']}"
                    )
                shift = (index + round_id) % len(MODES)
                for mode in MODES[shift:] + MODES[:shift]:
                    embed_query.cache_clear()
                    start = time.perf_counter()
                    hits = retrieve_for_eval(db, profile, query["query"], mode)
                    ordered = personalized_order(
                        hits, profile, "keyword" if mode == "keyword_fallback" else mode
                    )
                    elapsed_ms = (time.perf_counter() - start) * 1000
                    ids = [h.job.id for h in hits]
                    if set(ids) - eligible or len(ids) != len(set(ids)):
                        raise AssertionError("Ineligible or duplicate result")
                    observations.append(
                        {
                            "round": round_id + 1,
                            "query_id": query["id"],
                            "query": query["query"],
                            "mode": mode,
                            "raw_ids": ids,
                            "profile_ids": [hit.job.id for hit, _ in ordered],
                            "raw_ndcg10": ndcg_at_10(ids, grades) if grades else None,
                            "raw_precision5": (
                                precision_at_5(ids, grades) if grades else None
                            ),
                            "latency_ms": elapsed_ms,
                        }
                    )
    return observations, len(jobs), len(eligible)


def summarize(observations):
    summary = {}
    first = {mode: {} for mode in MODES}
    for mode in MODES:
        rows = [r for r in observations if r["mode"] == mode]
        once = [r for r in rows if r["round"] == 1]
        first[mode] = {r["query_id"]: r["raw_ndcg10"] for r in once}
        scored = [r for r in once if r["raw_ndcg10"] is not None]
        times = [r["latency_ms"] for r in rows]
        summary[mode] = {
            "scored_queries": len(scored),
            "no_positive_eligible_grade": len(once) - len(scored),
            "empty_queries": sum(not r["raw_ids"] for r in once),
            "raw_ndcg10": (
                statistics.mean(r["raw_ndcg10"] for r in scored) if scored else None
            ),
            "raw_precision5": (
                statistics.mean(r["raw_precision5"] for r in scored) if scored else None
            ),
            "p50_ms": percentile(times, 0.5),
            "p95_ms": percentile(times, 0.95),
        }
    deltas = {
        mode: {
            qid: value - first["keyword"][qid]
            for qid, value in first[mode].items()
            if value is not None
        }
        for mode in MODES[1:]
    }
    return summary, deltas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--human", type=Path)
    parser.add_argument("--rounds", type=int, default=4)
    args = parser.parse_args()
    if args.rounds < 1 or args.output.exists():
        parser.error("Use at least one round and a new output filename")
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    queries = [q for q in labels["queries"] if q["split"] == "development"]
    provenance = {"set": "agent-judged development", "labels_sha256": digest(LABELS)}
    if args.human:
        frozen = json.loads(args.human.read_text(encoding="utf-8"))
        if frozen["fixture_sha256"] != digest(FIXTURES) or frozen[
            "reference_sha256"
        ] != digest(LABELS):
            raise ValueError(
                "The frozen judgments refer to a different fixture or profile"
            )
        queries = frozen["queries"]
        provenance = {k: v for k, v in frozen.items() if k != "queries"}
        provenance.update(set="human", export_sha256=digest(args.human))
    if not queries or len({q["id"] for q in queries}) != len(queries):
        raise ValueError("Expected distinct query IDs")
    rows, active, eligible = compare(queries, labels, args.rounds)
    summary, deltas = summarize(rows)
    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provenance": provenance,
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "script_sha256": digest(Path(__file__)),
        "model": MODEL_KEY,
        "rounds": args.rounds,
        "active": active,
        "eligible": eligible,
        "summary": summary,
        "ndcg_delta_vs_keyword": deltas,
        "observations": rows,
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
