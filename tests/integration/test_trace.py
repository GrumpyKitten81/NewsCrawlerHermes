"""Issue #8: every fetched article has exactly one terminal decision per run."""

import json
import subprocess
import sys

import httpx
import pytest

from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository

pytestmark = pytest.mark.integration


def db_path(app):
    settings, config = app
    return settings.data_path(config) / "newscrawler.sqlite3"


def terminal_map(repo, run_id):
    return {
        row["article_id"]: row["outcome"]
        for row in repo.rows(
            "SELECT article_id,outcome FROM run_trace WHERE run_id=? AND stage='terminal'",
            (run_id,),
        )
    }


def test_first_run_traces_every_fetched_article(app, server):
    settings, config = app
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0
    assert result.trace == {"selected": 1, "irrelevant": 1}
    with Repository(db_path(app)) as repo:
        rows = repo.trace_rows(result.run_id)
        fetch = {row["article_id"]: row["outcome"] for row in rows if row["stage"] == "fetch"}
        assert set(fetch.values()) == {"fetched_new"}
        terminal = terminal_map(repo, result.run_id)
        assert sorted(terminal.values()) == ["irrelevant", "selected"]
        assert sum(result.trace.values()) == result.counts.fetched == len(terminal)


def test_repeat_run_terminals_from_cache_not_reinference(app, server):
    settings, config = app
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.code == 0 and second.counts.evaluated == 0
    assert set(second.trace) <= {
        "previously_selected",
        "cached_irrelevant",
        "cached_relevant",
        "already_issued",
    }
    assert sum(second.trace.values()) == second.counts.fetched == 2
    with Repository(db_path(app)) as repo:
        fetch = repo.rows(
            "SELECT outcome FROM run_trace WHERE run_id=? AND stage='fetch'", (second.run_id,)
        )
        assert {row["outcome"] for row in fetch} == {"known_unchanged"}


def test_content_duplicate_is_traced_with_representative(app, server):
    settings, config = app
    server.feed = (
        b'<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>'
        b"<item><guid>one</guid><title>Robotics and AI</title>"
        b"<link>https://news.test/one</link><description>Software for robots.</description>"
        b"<pubDate>Fri, 04 Dec 2026 10:00:00 +0100</pubDate></item>"
        b"<item><guid>two</guid><title>Robotics and AI</title>"
        b"<link>https://news.test/two</link><description>Software for robots.</description>"
        b"<pubDate>Fri, 04 Dec 2026 10:00:00 +0100</pubDate></item>"
        b"</channel></rss>"
    )
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0
    with Repository(db_path(app)) as repo:
        duplicates = repo.rows(
            "SELECT article_id,detail_json FROM run_trace WHERE run_id=? AND outcome='exact_duplicate'",
            (result.run_id,),
        )
        assert len(duplicates) == 1
        detail = json.loads(duplicates[0]["detail_json"])
        assert detail.get("representative_article_id")


def test_all_irrelevant_run_is_fully_traced_without_curation(app, server):
    settings, config = app
    settings = settings.model_copy(
        update={"http": settings.http.model_copy(update={"max_articles_per_source": 200})}
    )
    # Model mock marks every title != "Advertising" as relevant.
    items = "".join(
        f"<item><guid>adv-{n}</guid><title>Advertising</title>"
        f"<link>https://news.test/adv-{n}</link><description>Buy product {n}.</description></item>"
        for n in range(120)
    )
    server.feed = f'<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>{items}</channel></rss>'.encode()
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0
    assert result.counts.fetched == 120
    assert result.trace == {"irrelevant": 120}
    with Repository(db_path(app)) as repo:
        assert not repo.rows(
            "SELECT * FROM run_trace WHERE run_id=? AND stage='curation'", (result.run_id,)
        )
        assert len(terminal_map(repo, result.run_id)) == 120


def test_cli_diagnose_run_and_article(app, server, tmp_path, monkeypatch):
    settings, config = app
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0

    toml = tmp_path / "diagnose.toml"
    toml.write_text(
        'config_version = 1\n[storage]\ndata_dir = "%s"\n' % settings.data_path(config)
    )

    def invoke(*args):
        return subprocess.run(
            [sys.executable, "-m", "newscrawler_local", "--config", str(toml), *args],
            cwd=tmp_path,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )

    listing = invoke("diagnose", "run", "--run-id", result.run_id, "--json")
    assert listing.returncode == 0, listing.stderr
    payload = json.loads(listing.stdout)
    assert payload["status"] == "succeeded"
    assert payload["fetched_total"] == 2
    assert payload["terminal_counts"] == {"selected": 1, "irrelevant": 1}

    missing = invoke("diagnose", "run", "--run-id", "does-not-exist", "--json")
    assert missing.returncode == 1

    article = invoke("diagnose", "article", "https://news.test/a", "--json")
    assert article.returncode == 0, article.stderr
    disposition = json.loads(article.stdout)
    assert disposition["status"] == "succeeded"
    assert disposition["article"]["canonical_key"]


def test_email_diagnostics_complete_and_run_scoped(app, server):
    from newscrawler_local.delivery.renderer import html, markdown

    settings, config = app
    settings.output.include_rejected = True
    settings.http.max_articles_per_source = 200
    entries = [
        f"<item><guid>ad-{i}</guid><title>Advertising</title>"
        f"<link>https://news.test/ad-{i}</link><description>Buy product {i}</description></item>"
        for i in range(120)
    ] + [
        f"<item><guid>robot-{i}</guid><title>Robot {i}</title>"
        f"<link>https://news.test/robot-{i}</link><description>AI {i}</description></item>"
        for i in range(5)
    ]
    server.feed = ("<rss version='2.0'><channel><title>T</title>"
                   + "".join(entries) + "</channel></rss>").encode()
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0 and result.counts.selected == 3
    with Repository(db_path(app)) as repo:
        snapshot = json.loads(repo.newsletter(result.newsletter["id"])["snapshot_json"])
    diagnostics = snapshot["diagnostics"]
    assert len(diagnostics) == 122
    assert sum(d["status"] == "irrelevant" for d in diagnostics) == 120
    assert sum(d["status"] == "quota_excluded" for d in diagnostics) == 2
    assert all(d["source_name"] == "Test source" and d["url"] for d in diagnostics)
    for rendered in (html(snapshot), markdown(snapshot)):
        assert "Diagnostics: rejected articles (122)" in rendered
        assert rendered.count("[Rejected]") == 120
        assert rendered.count("[Optimization]") == 2
        assert "https://news.test/ad-119" in rendered
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.code == 0 and second.newsletter is None


def test_rejection_only_digest_is_opt_in(app, server):
    settings, config = app
    settings.output.include_rejected = True
    server.feed = (
        b"<rss version='2.0'><channel><title>T</title>"
        b"<item><guid>ad</guid><title>Advertising</title>"
        b"<link>https://news.test/ad</link><description>Buy.</description></item>"
        b"</channel></rss>"
    )
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0 and result.counts.selected == 0
    with Repository(db_path(app)) as repo:
        snapshot = json.loads(repo.newsletter(result.newsletter["id"])["snapshot_json"])
    assert snapshot["items"] == []
    assert len(snapshot["diagnostics"]) == 1
    assert snapshot["diagnostics"][0]["status"] == "irrelevant"
