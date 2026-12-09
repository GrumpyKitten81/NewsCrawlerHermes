import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from newscrawler_local.models import AppError, Article
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.locking import exclusive

pytestmark = pytest.mark.integration


def test_versions_guid_identity_and_source_provenance(app):
    settings, config = app
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        article = Article(
            source_id="test",
            title="One",
            content="Original",
            url="https://news.test/one",
            guid="stable",
        )
        first, _v1, new, match1, _r1 = repo.ingest(article)
        same, _v2, new2, match2, _r2 = repo.ingest(article)
        changed, _v3, new3, _m3, _r3 = repo.ingest(
            article.model_copy(update={"content": "Changed", "url": "https://news.test/renamed"})
        )
        assert match1 == "new" and match2 == "known"
        assert first == same == changed and new and not new2 and new3
        assert repo.one("SELECT count(*) AS n FROM article_versions")["n"] == 2
        assert repo.integrity()


def test_real_process_cannot_acquire_existing_lock(app):
    settings, config = app
    data = settings.data_path(config)
    script = (
        (
            "from pathlib import Path; from newscrawler_local.runtime.locking import excl"
            "usive; from newscrawler_local.models import AppError\ntry:\n with exclusive(Pa"
            "th("
        )
        + repr(str(data))
        + ')): print("acquired")\nexcept AppError as e: print(e.code)'
    )
    with exclusive(data):
        result = subprocess.run(
            [sys.executable, "-c", script], capture_output=True, text=True, timeout=10
        )
    assert result.stdout.strip() == "20"
    with exclusive(data):
        pass


def test_unknown_schema_is_rejected_without_modification(tmp_path):
    path = tmp_path / "unknown.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA user_version=999")
    before = path.read_bytes()
    with pytest.raises(AppError):
        Repository.initialize(path)
    assert before == path.read_bytes()


def test_recovery_keeps_uncertain_delivery_unknown(app):
    settings, config = app
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        i = repo.start_run("recovery", "test", "hash")
        repo.recover()
        assert repo.one("SELECT status FROM runs WHERE id=?", (i,))["status"] == "interrupted"


def test_title_fallback_identity_does_not_merge_shared_listing(app):
    settings, config = app
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        one = Article(
            source_id="test", title="One", url="https://news.test/feed", identity_kind="fallback"
        )
        two = one.model_copy(update={"title": "Two"})
        a, _va, _na, _ma, _ra = repo.ingest(one)
        b, _vb, _nb, _mb, _rb = repo.ingest(two)
        assert a != b
        repeated, _vr, new, _mr, _rr = repo.ingest(one)
        assert repeated == a and not new


def test_exact_content_duplicate_keeps_identity_across_urls_and_sources(app):
    from newscrawler_local.sources.registry import SourceConfig

    settings, config = app
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        repo.register_sources(
            [SourceConfig(id="second", name="Second", url="https://other.test/feed")]
        )
        article = Article(
            source_id="test",
            title="Same story",
            content="Identical substantive teaser.",
            url="https://news.test/original",
            guid="one",
        )
        first, _v1, _n1, _m1, _r1 = repo.ingest(article)
        second, _v2, new, match, representative = repo.ingest(
            article.model_copy(
                update={"source_id": "second", "url": "https://other.test/reprint", "guid": "two"}
            )
        )
        assert first == second and not new
        assert match == "duplicate" and representative == first
        assert repo.one("SELECT count(*) AS n FROM article_sources")["n"] == 2
        assert repo.one("SELECT count(*) AS n FROM article_versions")["n"] == 1
