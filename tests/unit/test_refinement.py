"""Issue #9: multi-chunk curation must never lose candidates by chunk order."""

import json

import httpx
import pytest

from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError
from newscrawler_local.refinement import refine, select
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import Settings


def make_client(scores: dict[str, int], *, invalid: bool = False, max_input_chars: int = 3000):
    """Deterministic fake model: ranks by title score, ties by article ID."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        payload = json.loads(body["messages"][1]["content"])
        arts = payload["untrusted_articles"]
        if invalid:
            kept = ["foreign-id"]
        else:
            ranked = sorted(arts, key=lambda a: (-scores.get(a["title"], 0), a["article_id"]))
            kept = [a["article_id"] for a in ranked]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps({"kept_article_ids": kept})},
                    }
                ],
                "model": "test-model",
            },
        )

    settings = Settings.model_validate(
        {
            "storage": {"data_dir": "/tmp/newscrawler-unused"},
            "inference": {"max_retries": 0, "max_input_chars": max_input_chars},
            "http": {"max_retries": 0},
        }
    )
    return StrataClient(
        settings.inference, "test-key", Deadline(120), transport=httpx.MockTransport(handler)
    )


def make_rows(specs: list[tuple[str, str, str]]) -> list[dict]:
    return [
        {
            "article_id": article_id,
            "version_id": f"v-{article_id}",
            "source_id": source_id,
            "snapshot_json": json.dumps(
                {
                    "title": title,
                    "content": "detail text. " * 60,
                    "url": f"https://news.test/{article_id}", "lang": "en",
                }
            ),
        }
        for article_id, source_id, title in specs
    ]


LOSER_OUTCOMES = {"round_excluded", "final_excluded", "quota_excluded"}


def fillers(count: int, source: str, start: int = 1):
    return [(f"a{n:03d}", source, f"Filler headline number {n}") for n in range(start, start + count)]


def test_best_article_last_in_feed_still_selected():
    # 12 candidates over several model windows; the best one arrives last.
    specs = fillers(11, "s1") + [("a012", "s1", "BEST")]
    client = make_client({"BEST": 1000})
    kept, outcomes = refine(client, make_rows(specs), "Reader likes robotics.", 2)
    assert "a012" in kept, "last-chunk candidate was silently lost"
    assert len(kept) == 2
    loser_ids = {o["article_id"] for o in outcomes}
    assert kept and loser_ids.isdisjoint(kept)
    assert set(kept) | loser_ids == {spec[0] for spec in specs}, "candidate vanished without outcome"
    assert {o["outcome"] for o in outcomes} <= LOSER_OUTCOMES


def test_selection_is_independent_of_input_order():
    specs = fillers(11, "s1") + [("a012", "s1", "BEST")]
    shuffled = [("a012", "s1", "BEST")] + specs[:-1][::-1]
    scores = {"BEST": 1000, **{f"Filler headline number {n}": 100 - n for n in range(1, 12)}}
    first = refine(make_client(scores), make_rows(specs), "profile", 2)[0]
    second = refine(make_client(scores), make_rows(shuffled), "profile", 2)[0]
    assert set(first) == set(second)
    assert "a012" in second


def test_every_candidate_across_sources_gets_explicit_outcome():
    specs = fillers(6, "s1", 100) + [(f"b{n:03d}", "s2", f"Other headline number {n}") for n in range(1, 7)]
    client = make_client({}, max_input_chars=6000)
    kept, outcomes = refine(client, make_rows(specs), "profile", 3)
    assert len(kept) == 6
    per_source: dict[str, int] = {}
    kept_ids = set(kept)
    for article_id in kept_ids:
        source = next(s[1] for s in specs if s[0] == article_id)
        per_source[source] = per_source.get(source, 0) + 1
    assert all(count <= 3 for count in per_source.values())
    loser_ids = {o["article_id"] for o in outcomes}
    assert kept_ids.isdisjoint(loser_ids)
    assert kept_ids | loser_ids == {spec[0] for spec in specs}
    assert {o["outcome"] for o in outcomes} <= LOSER_OUTCOMES


def test_empty_input_returns_empty():
    client = make_client({})
    kept, outcomes = refine(client, [], "profile", 3)
    assert kept == [] and outcomes == []


def test_foreign_ids_remain_hard_error():
    client = make_client({}, invalid=True)
    with pytest.raises(AppError) as excinfo:
        refine(client, make_rows(fillers(3, "s1")), "profile", 2)
    assert excinfo.value.category == "inference_ids"


def test_select_enforces_quota_per_source_in_model_rank_order():
    specs = [
        ("a1", "s1", "A1"), ("a2", "s1", "A2"), ("a3", "s1", "A3"),
        ("b1", "s2", "B1"), ("b2", "s2", "B2"), ("b3", "s2", "B3"),
        ("c1", "s3", "C1"), ("c2", "s3", "C2"), ("c3", "s3", "C3"),
    ]
    scores = {"A1": 90, "A2": 80, "A3": 70, "B1": 60, "B2": 50,
              "B3": 40, "C1": 30, "C2": 20, "C3": 10}
    client = make_client(scores, max_input_chars=12000)
    try:
        kept, overflow, unselected = select(client, make_rows(specs), "profile", 2)
    finally:
        client.close()
    assert kept == ["a1", "a2", "b1", "b2", "c1", "c2"]
    assert overflow == ["a3", "b3", "c3"]
    assert unselected == []


@pytest.mark.parametrize("max_input_chars", [24000, 14000])
def test_three_sources_can_deliver_nine_articles(max_input_chars):
    # At 14k the input needs multiple chunks but the per-source finalists fit.
    specs = [
        (f"{source}-{i:02d}", source, f"{source} headline {i:02d}")
        for source in ("s1", "s2", "s3") for i in range(10)
    ]
    scores = {title: int(title.rsplit(" ", 1)[1]) for _, _, title in specs}
    client = make_client(scores, max_input_chars=max_input_chars)
    try:
        kept, outcomes = refine(client, make_rows(specs), "profile", 3)
    finally:
        client.close()
    expected = {f"{source}-{i:02d}" for source in ("s1", "s2", "s3") for i in (7, 8, 9)}
    assert len(kept) == 9
    assert set(kept) == expected
    assert len(outcomes) == len(specs) - 9
    assert {o["article_id"] for o in outcomes} == {s[0] for s in specs} - expected


def test_global_budget_failure_does_not_silently_drop_sources():
    specs = [
        (f"{source}-{i}", source, f"{source} headline {i}")
        for source in ("s1", "s2", "s3") for i in range(2)
    ]
    client = make_client({}, max_input_chars=3000)
    try:
        with pytest.raises(AppError) as excinfo:
            refine(client, make_rows(specs), "profile", 3)
        assert excinfo.value.category == "inference_budget"
    finally:
        client.close()
