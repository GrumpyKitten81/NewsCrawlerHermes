import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from newscrawler_local.maintenance import backup, cleanup, import_legacy, months_ago, restore
from newscrawler_local.models import AppError
from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository

pytestmark = pytest.mark.integration


def test_backup_restore_and_tamper_detection(app, server, tmp_path):
    settings, config = app
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        backup(repo, settings, config, tmp_path / "backup")
    restored = restore(tmp_path / "backup", tmp_path / "restored")
    with Repository(Path(restored["data_dir"]) / "newscrawler.sqlite3") as repo:
        assert repo.integrity()
        newsletter = repo.newsletter(result.newsletter["id"])
        assert newsletter["status"] == "error" and json.loads(newsletter["paths_json"]) == {}
        assert repo.one("SELECT count(*) AS n FROM articles")["n"] == 2
    (tmp_path / "backup/profile.txt").write_text("tampered")
    with pytest.raises(AppError):
        restore(tmp_path / "backup", tmp_path / "invalid")
    assert not (tmp_path / "invalid").exists()


def test_legacy_import_is_readonly_historical_and_repeatable(app, tmp_path):
    settings, config = app
    legacy = tmp_path / "old.db"
    with closing(sqlite3.connect(legacy)) as db, db:
        db.execute(
            "CREATE TABLE news_articles(source TEXT,title TEXT,content TEXT,link TEXT"
            ",hash TEXT,date_published TEXT,relevant TEXT)"
        )
        for i in range(2):
            db.execute(
                "INSERT INTO news_articles VALUES(?,?,?,?,?,?,?)",
                (
                    "Legacy listing",
                    "Story " + str(i),
                    "Teaser",
                    "https://example.test/legacy-listing",
                    str(i),
                    "2026-12-01 10:00:00",
                    "true",
                ),
            )
    before = legacy.read_bytes()
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        dry = import_legacy(repo, legacy, dry_run=True)
        assert dry["importable"] == 2 and len(dry["problems"]) == 2
        assert repo.one("SELECT count(*) AS n FROM articles")["n"] == 0
        result = import_legacy(repo, legacy, dry_run=False)
        assert result["importable"] == 2
        assert repo.one("SELECT count(*) AS n FROM articles WHERE historical=1")["n"] == 2
        assert repo.ensure_evaluations("profile-key", ["legacy"], 100) == []
        assert import_legacy(repo, legacy, dry_run=False)["already_imported"]
        assert repo.integrity()
    assert legacy.read_bytes() == before


def test_calendar_retention_is_not_thirty_day_approximation():
    assert months_ago(1, datetime(2024, 3, 31, tzinfo=UTC)).startswith("2024-02-29")


def test_cleanup_protects_error_work_and_preserves_identity(app, server):
    settings, config = app
    server.inference_error = True
    run_pipeline(settings, config, transport=httpx.MockTransport(server))
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        with repo.db:
            repo.db.execute("UPDATE articles SET first_seen='2000-01-01T00:00:00+00:00'")
            # Even old articles cannot be removed while their evaluation failed.
            for version in repo.rows("SELECT id,snapshot_json FROM article_versions"):
                value = json.loads(version["snapshot_json"])
                value["published_at"] = "2000-01-01T00:00:00+00:00"
                repo.db.execute(
                    "UPDATE article_versions SET snapshot_json=? WHERE id=?",
                    (json.dumps(value), version["id"]),
                )
        assert cleanup(repo, settings, config, dry_run=True)["article_contents"] == 0
        with repo.db:
            repo.db.execute("UPDATE evaluations SET status='irrelevant'")
        assert cleanup(repo, settings, config, dry_run=False)["article_contents"] == 2
        assert repo.one("SELECT count(*) AS n FROM articles WHERE purged=1")["n"] == 2
        assert repo.integrity()


def test_deleted_newsletter_keeps_compact_output_identity(app, server):
    settings, config = app
    run_pipeline(settings, config, transport=httpx.MockTransport(server))
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        with repo.db:
            repo.db.execute("UPDATE newsletters SET created_at='2000-01-01T00:00:00+00:00'")
        cleanup(repo, settings, config, dry_run=False)
        assert repo.newsletter() is None
        pending = repo.ensure_evaluations("a-new-profile-key", ["test"], 100)
        # Only the never-issued advertising item is eligible for the new profile.
        assert (
            len(pending) == 1 and json.loads(pending[0]["snapshot_json"])["title"] == "Advertising"
        )


def test_legacy_exact_duplicate_remains_historical_with_valid_current_version(app, tmp_path):
    from newscrawler_local.models import Article

    settings, config = app
    source = tmp_path / "legacy.jsonl"
    source.write_text(
        json.dumps(
            {
                "source": "Old",
                "title": "Same",
                "content": "Same teaser",
                "link": "https://old.test/a",
                "hash": "old-hash",
                "lang": "en",
            }
        )
        + "\n"
    )
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        import_legacy(repo, source, dry_run=False, jsonl=True)
        article_id, _version, new, _match, _rep = repo.ingest(
            Article(
                source_id="test",
                title="Same",
                content="Same teaser",
                url="https://news.test/new-url",
            )
        )
        assert not new
        current = repo.one(
            "SELECT a.historical,v.id FROM articles a JOIN article_versions v "
            "ON v.id=a.current_version WHERE a.id=?",
            (article_id,),
        )
        assert current and current["historical"] == 1
        assert repo.integrity()
