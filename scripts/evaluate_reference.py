"""Measure relevance quality against an explicitly supplied human-labelled JSONL set."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from newscrawler_local.delivery.renderer import atomic_write
from newscrawler_local.evaluation import SYSTEM, batches, evaluate
from newscrawler_local.inference.secrets import strata_key
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import fingerprint, utcnow
from newscrawler_local.pipeline import load_profile
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import load_settings


class ReferenceArticle(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    source_id: str
    title: str
    content: str
    lang: str
    relevant: bool


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    articles = [
        ReferenceArticle.model_validate_json(line)
        for line in args.dataset.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(articles) < 100 or len({a.id for a in articles}) != len(articles):
        parser.error("At least 100 manually labelled articles with unique IDs are required")
    settings = load_settings(args.config)
    profile = load_profile(settings, args.config)
    sources = {s.id: s for s in settings.sources}
    if {a.source_id for a in articles} - sources.keys():
        parser.error("Dataset contains unknown sources")
    runs = []
    for _ in range(args.repeats):
        started = time.monotonic()
        client = StrataClient(
            settings.inference,
            strata_key(settings, args.config),
            Deadline(settings.runtime.run_timeout_seconds),
        )
        predictions = {}
        try:
            for source_id, source in sources.items():
                rows = [
                    {
                        "article_id": a.id,
                        "source_id": a.source_id,
                        "snapshot_json": a.model_dump_json(),
                    }
                    for a in articles
                    if a.source_id == source_id
                ]
                for batch in batches(
                    rows,
                    max_articles=settings.inference.max_batch_articles,
                    max_chars=settings.inference.max_input_chars,
                    overhead=len(SYSTEM) + len(profile) + len(source.rules) + 500,
                ):
                    predictions.update(evaluate(client, batch, profile, source.rules))
        finally:
            client.close()
        tp = sum(predictions[a.id] and a.relevant for a in articles)
        fp = sum(predictions[a.id] and not a.relevant for a in articles)
        fn = sum(not predictions[a.id] and a.relevant for a in articles)
        runs.append(
            {
                "seconds": time.monotonic() - started,
                "precision": tp / (tp + fp) if tp + fp else 0,
                "recall": tp / (tp + fn) if tp + fn else 0,
                "true_positive": tp,
                "false_positive": fp,
                "false_negative": fn,
            }
        )
    latencies = sorted(r["seconds"] for r in runs)
    p95 = latencies[
        min(len(latencies) - 1, max(0, __import__("math").ceil(0.95 * len(latencies)) - 1))
    ]
    report = {
        "schema_version": "1.0",
        "created_at": utcnow(),
        "dataset_hash": fingerprint([a.model_dump() for a in articles]),
        "articles": len(articles),
        "platform": platform.platform(),
        "model": settings.inference.model,
        "model_revision": settings.inference.model_revision,
        "runs": runs,
        "p50_seconds": statistics.median(latencies),
        "p95_seconds": p95,
        "quality_targets_met": all(r["precision"] >= 0.9 and r["recall"] >= 0.85 for r in runs),
        "scope": "relevance_only; story deduplication requires separate human review",
    }
    atomic_write(args.output, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
