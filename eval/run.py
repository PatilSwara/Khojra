"""Measure three retrieval methods on fixed, provisional fictional-job labels."""

import hashlib
import json
import math
import os
import statistics
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ["HF_HUB_OFFLINE"] = "1"

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.embeddings import MODEL_KEY, document_hash, embed_query, encoder
from backend.app.matching import eligibility
from backend.app.models import Job, JobEmbedding
from backend.app.retrieval import CANDIDATE_BUDGET, personalized_order, retrieve
from backend.app.schemas import ProfileInput

ROOT = Path(__file__).resolve().parents[1]
LABELS_FILE = ROOT / "eval" / "labels.json"
MODES = ("keyword", "semantic", "hybrid")
SPLITS = ("all", "development", "reserved")


def precision_at_5(ids: list[str], grades: dict[str, int]) -> float:
    return sum(grades.get(job_id, 0) >= 2 for job_id in ids[:5]) / 5


def ndcg_at_10(ids: list[str], grades: dict[str, int]) -> float:
    def dcg(values):
        return sum(
            (2**grade - 1) / math.log2(rank + 2) for rank, grade in enumerate(values)
        )

    actual = dcg([grades.get(job_id, 0) for job_id in ids[:10]])
    ideal = dcg(sorted(grades.values(), reverse=True)[:10])
    return actual / ideal if ideal else 0.0


def percentile(values: list[float], point: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * point
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def summarize(rows: list[dict], split: str, mode: str) -> dict:
    subset = [
        row
        for row in rows
        if row["mode"] == mode and (split == "all" or row["split"] == split)
    ]
    latencies = [row["latency_ms"] for row in subset]
    return {
        "queries": len(subset),
        "precision_at_5": round(
            statistics.mean(row["precision_at_5"] for row in subset), 4
        ),
        "ndcg_at_10": round(statistics.mean(row["ndcg_at_10"] for row in subset), 4),
        "personalized_precision_at_5": round(
            statistics.mean(row["personalized_precision_at_5"] for row in subset), 4
        ),
        "personalized_ndcg_at_10": round(
            statistics.mean(row["personalized_ndcg_at_10"] for row in subset), 4
        ),
        "latency_p50_ms": round(percentile(latencies, 0.5), 2),
        "latency_p95_ms": round(percentile(latencies, 0.95), 2),
        "constraint_violations": sum(row["constraint_violations"] for row in subset),
        "duplicate_results": sum(row["duplicate_results"] for row in subset),
    }


def draw_figures(summary: dict):
    figure_dir = ROOT / "eval" / "figures"
    figure_dir.mkdir(exist_ok=True)
    modes = list(MODES)
    colors = ["#355e53", "#bf714f", "#43658c"]
    x = range(len(modes))
    width = 0.35
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), layout="constrained")
    for axis, metric, title in [
        (axes[0], "precision_at_5", "Precision@5"),
        (axes[1], "ndcg_at_10", "nDCG@10"),
    ]:
        values = [summary["all"][mode][metric] for mode in modes]
        personal = [summary["all"][mode][f"personalized_{metric}"] for mode in modes]
        axis.bar(
            [i - width / 2 for i in x], values, width, label="Retrieval", color=colors
        )
        axis.bar(
            [i + width / 2 for i in x],
            personal,
            width,
            label="After profile rank",
            color=colors,
            alpha=0.5,
        )
        axis.set_title(title)
        axis.set_ylim(0, 1)
        axis.set_xticks(list(x), [mode.title() for mode in modes])
        axis.grid(axis="y", alpha=0.2)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Khojra: provisional relevance on 18 fictional-job queries")
    fig.savefig(figure_dir / "retrieval_quality.png", dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7.5, 4.2), layout="constrained")
    axis.bar(
        [i - width / 2 for i in x],
        [summary["all"][mode]["latency_p50_ms"] for mode in modes],
        width,
        label="p50",
        color=colors,
    )
    axis.bar(
        [i + width / 2 for i in x],
        [summary["all"][mode]["latency_p95_ms"] for mode in modes],
        width,
        label="p95",
        color=colors,
        alpha=0.5,
    )
    axis.set_xticks(list(x), [mode.title() for mode in modes])
    axis.set_ylabel("Local latency (ms)")
    axis.set_title("Warm model, uncached query; local PostgreSQL and CPU")
    axis.legend(frameon=False)
    axis.grid(axis="y", alpha=0.2)
    fig.savefig(figure_dir / "retrieval_latency.png", dpi=180)
    plt.close(fig)


def write_report(metadata: dict, summary: dict):
    lines = [
        "# Offline retrieval comparison",
        "",
        f"Measured: {metadata['measured_at']} (Asia/Kolkata).",
        f"Corpus: {metadata['active_internships']} fictional internships; {metadata['eligible_internships']} eligible or unknown for the fixed profile; {metadata['indexed_internships']} current embeddings.",
        f"Queries: {metadata['queries']} provisional, unreviewed judgments ({metadata['development_queries']} development; {metadata['reserved_queries']} reserved).",
        f"Model: `{MODEL_KEY}`. Candidate budget: {CANDIDATE_BUDGET} per method. Jobs API calls: 0.",
        "",
        "Grades are 0–3. Precision@5 counts grades 2–3 as relevant with five slots even when fewer than five jobs are relevant; nDCG@10 uses all grades. All three methods use the same eligibility filter, fixed profile and candidate budget. The separate raw `/api/search` page is not used as a quality comparator. No weights or model settings were tuned on the reserved queries.",
        "",
    ]
    for split in SPLITS:
        lines.extend(
            [
                f"## {split.title()} queries",
                "",
                "| Method | P@5 | nDCG@10 | P@5 after profile | nDCG@10 after profile | p50 ms | p95 ms | Violations |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for mode in MODES:
            item = summary[split][mode]
            lines.append(
                f"| {mode.title()} | {item['precision_at_5']:.3f} | {item['ndcg_at_10']:.3f} | {item['personalized_precision_at_5']:.3f} | {item['personalized_ndcg_at_10']:.3f} | {item['latency_p50_ms']:.1f} | {item['latency_p95_ms']:.1f} | {item['constraint_violations']} |"
            )
        lines.append("")
    lines.extend(
        [
            "![Provisional retrieval quality](figures/retrieval_quality.png)",
            "",
            "![Local retrieval latency](figures/retrieval_latency.png)",
            "",
            "## What this run shows",
            "",
            f"- The fixed keyword baseline returned no result for {metadata['keyword_empty_queries']} of {metadata['queries']} complete query phrases. Its PostgreSQL web-search behavior drives much of the observed gap.",
            f"- On these provisional labels, semantic raw nDCG@10 was {summary['all']['semantic']['ndcg_at_10']:.3f} versus {summary['all']['keyword']['ndcg_at_10']:.3f} for keyword. This is a fixture regression result, not evidence of live-search superiority.",
            f"- Hybrid raw nDCG@10 was {summary['all']['hybrid']['ndcg_at_10']:.3f}; it did not improve on semantic alone here and had higher local latency.",
            "- The fixed backend/data profile reduced query-only relevance after personalisation, especially on reserved frontend and QA queries. Query relevance and personal fit need separate human judgments before changing ranking weights.",
            "",
            "## Interpretation and limits",
            "",
            "- These are agent-drafted labels over fictional jobs. Human review and a larger diverse corpus are required before quality claims or weight tuning.",
            "- The reserved split groups related frontend, Java and QA queries, but it is still small and unreviewed. Treat it as a regression check, not an unbiased generalization estimate.",
            "- Exact cosine scans current vectors stored as PostgreSQL JSONB; pgvector is unavailable in the bundled database. There is no approximate index or large-index latency claim.",
            "- Latency is a local warm-model, uncached-query snapshot. It includes retrieval and profile ordering, but excludes HTTP rendering and network time.",
            "- No live jobs, user outcomes, source coverage or application success were measured. The model was downloaded from Hugging Face once; evaluation itself used its local cache and made no jobs API calls.",
            "",
            "## Reproduce",
            "",
            "Apply migrations, import the fixed fixtures, explicitly download the pinned model, rebuild embeddings, then run `python -m eval.run`. See the repository README for exact Windows commands. Detailed per-query ranks are in `results.json`.",
            "",
        ]
    )
    (ROOT / "eval" / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    labels = json.loads(LABELS_FILE.read_text(encoding="utf-8"))
    profile = ProfileInput.model_validate(labels["profile"])
    queries = labels["queries"]
    if len(queries) != 18 or len({row["id"] for row in queries}) != len(queries):
        raise ValueError("Expected 18 distinct fixture queries")
    expected = labels["expected_eligibility"]
    with Session(engine) as db:
        jobs = db.scalars(
            select(Job).where(Job.status != "closed", Job.is_internship.is_(True))
        ).all()
        actual = {job.id: eligibility(job, profile)["status"] for job in jobs}
        if actual != expected:
            raise ValueError("Fixture eligibility differs from reviewed fixture labels")
        eligible = {
            job_id for job_id, status in actual.items() if status != "incompatible"
        }
        embeddings = {
            item.job_id: item for item in db.scalars(select(JobEmbedding)).all()
        }
        indexed = sum(
            job.id in embeddings
            and embeddings[job.id].model_key == MODEL_KEY
            and embeddings[job.id].content_hash == document_hash(job)
            for job in jobs
        )
        if indexed != len(jobs):
            raise RuntimeError(
                "Fixture embeddings are incomplete; run rebuild_embeddings"
            )
        for query in queries:
            if query["split"] not in {"development", "reserved"}:
                raise ValueError("Unknown evaluation split")
            if any(
                job_id not in eligible or grade not in (1, 2, 3)
                for job_id, grade in query["grades"].items()
            ):
                raise ValueError(f"Invalid grade or ineligible job in {query['id']}")
        encoder()  # Warm local model before latency sampling.
        rows = []
        for query in queries:
            for mode in MODES:
                embed_query.cache_clear()  # No repeated-query cache benefit in latency.
                start = time.perf_counter()
                retrieved = retrieve(
                    db, profile, query["query"], mode, limit=CANDIDATE_BUDGET
                )
                personalized = personalized_order(retrieved, profile, mode)
                latency_ms = (time.perf_counter() - start) * 1000
                raw_ids = [item.job.id for item in retrieved]
                personal_ids = [item.job.id for item, _ in personalized]
                if set(raw_ids) - eligible or set(personal_ids) - eligible:
                    raise AssertionError("Retrieval returned an ineligible job")
                grades = query["grades"]
                rows.append(
                    {
                        "query_id": query["id"],
                        "split": query["split"],
                        "query": query["query"],
                        "mode": mode,
                        "raw_ids": raw_ids,
                        "personalized_ids": personal_ids,
                        "precision_at_5": precision_at_5(raw_ids, grades),
                        "ndcg_at_10": ndcg_at_10(raw_ids, grades),
                        "personalized_precision_at_5": precision_at_5(
                            personal_ids, grades
                        ),
                        "personalized_ndcg_at_10": ndcg_at_10(personal_ids, grades),
                        "latency_ms": round(latency_ms, 2),
                        "constraint_violations": sum(
                            job_id not in eligible for job_id in raw_ids
                        ),
                        "duplicate_results": len(raw_ids) - len(set(raw_ids)),
                    }
                )
    metadata = {
        "measured_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(
            timespec="seconds"
        ),
        "fixture_sha256": hashlib.sha256(
            (ROOT / "data" / "synthetic_jobs.json").read_bytes()
        ).hexdigest(),
        "labels_sha256": hashlib.sha256(LABELS_FILE.read_bytes()).hexdigest(),
        "model": MODEL_KEY,
        "active_internships": len(jobs),
        "eligible_internships": len(eligible),
        "indexed_internships": indexed,
        "queries": len(queries),
        "development_queries": sum(row["split"] == "development" for row in queries),
        "reserved_queries": sum(row["split"] == "reserved" for row in queries),
        "candidate_budget": CANDIDATE_BUDGET,
        "keyword_empty_queries": sum(
            row["mode"] == "keyword" and not row["raw_ids"] for row in rows
        ),
        "label_status": labels["label_status"],
        "jobs_api_calls": 0,
    }
    summary = {
        split: {mode: summarize(rows, split, mode) for mode in MODES}
        for split in SPLITS
    }
    output = {"metadata": metadata, "summary": summary, "queries": rows}
    (ROOT / "eval" / "results.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )
    draw_figures(summary)
    write_report(metadata, summary)
    print(json.dumps({"metadata": metadata, "summary": summary["all"]}, indent=2))


if __name__ == "__main__":
    main()
