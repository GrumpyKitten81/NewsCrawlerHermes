"""Consistent backup, verified restore, retention and read-only legacy import."""

from __future__ import annotations

import calendar
import hashlib
import json
import shutil
import sqlite3
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from newscrawler_local.delivery.renderer import atomic_write
from newscrawler_local.models import AppError, Article, Record, fingerprint, utcnow
from newscrawler_local.repository import Repository
from newscrawler_local.settings import Settings
from newscrawler_local.sources.normalize import canonical_url, plain_text, timestamp
from newscrawler_local.sources.registry import SourceConfig


def backup(repo: Repository, settings: Settings, config: Path, destination: Path) -> Record:
    if destination.exists():
        raise AppError("Backup-Ziel muss neu sein.", category="configuration", code=2)
    data = settings.data_path(config).resolve()
    output = settings.output_path(config).resolve()
    if destination.resolve().is_relative_to(output) or destination.resolve() == data:
        raise AppError(
            "Backup-Ziel darf nicht im Exportverzeichnis liegen.", category="configuration", code=2
        )
    temporary = destination.parent / ("." + destination.name + "-" + uuid.uuid4().hex)
    temporary.mkdir(parents=True, mode=0o700)
    try:
        with closing(sqlite3.connect(temporary / "newscrawler.sqlite3")) as target:
            repo.db.backup(target)
        shutil.copyfile(config, temporary / "config.original.toml")
        shutil.copyfile(settings.profile_path(config), temporary / "profile.txt")
        # Export snapshots are authoritative; copy available outputs, never arbitrary paths.
        for row in repo.rows("SELECT id,paths_json FROM newsletters"):
            for format_name, filename in json.loads(row["paths_json"]).items():
                original = Path(filename)
                if original.is_file() and original.resolve().is_relative_to(output):
                    target_dir = temporary / "newsletters" / row["id"]
                    target_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
                    shutil.copyfile(
                        original,
                        target_dir / f"digest.{ {'markdown': 'md'}.get(format_name, format_name) }",
                    )
        hashes = {
            str(p.relative_to(temporary)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in temporary.rglob("*")
            if p.is_file()
        }
        atomic_write(
            temporary / "manifest.json",
            json.dumps(
                {"schema_version": "1.0", "created_at": utcnow(), "files": hashes}, indent=2
            ),
        )
        temporary.rename(destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return {"status": "succeeded", "backup_dir": str(destination.resolve()), "files": len(hashes)}


def restore(source: Path, destination: Path) -> Record:
    if destination.exists():
        raise AppError(
            "Restore ausschließlich in ein neues Datenverzeichnis.",
            category="configuration",
            code=2,
        )
    try:
        manifest = json.loads((source / "manifest.json").read_text())
        for relative, digest in manifest["files"].items():
            path = (source / relative).resolve()
            if (
                not path.is_relative_to(source.resolve())
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest
            ):
                raise ValueError("Invalid backup checksum or path")
        with Repository(source / "newscrawler.sqlite3", readonly=True) as repo:
            if not repo.integrity():
                raise ValueError("Invalid database integrity")
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        raise AppError(
            "Backup ungültig oder Prüfsummen fehlerhaft.", category="backup", code=2
        ) from exc
    temporary = destination.parent / ("." + destination.name + "-restore-" + uuid.uuid4().hex)
    try:
        temporary.mkdir(parents=True, mode=0o700)
        for relative in manifest["files"]:
            target = temporary / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / relative, target)
        with Repository(temporary / "newscrawler.sqlite3") as repo:
            repo.recover()
            for newsletter in repo.rows("SELECT id FROM newsletters"):
                # Re-export snapshots at the restored location on next run, not old absolute paths.
                repo.rendered(newsletter["id"], None, "restore_reexport")
            repo.set_state("service", {"state": "stopped", "restored_at": utcnow()})
        temporary.rename(destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return {
        "status": "succeeded",
        "data_dir": str(destination.resolve()),
        "configuration": (
            "config.original.toml contains original paths; explicitly adjust data/profile"
            "/output paths before starting"
        ),
    }


def months_ago(months: int, now: datetime | None = None) -> str:
    today = now or datetime.now(UTC)
    index = today.year * 12 + today.month - 1 - months
    year, month = divmod(index, 12)
    month += 1
    return today.replace(
        year=year, month=month, day=min(today.day, calendar.monthrange(year, month)[1])
    ).isoformat(timespec="seconds")


def cleanup(repo: Repository, settings: Settings, config: Path, *, dry_run: bool) -> Record:
    cutoff = months_ago(settings.storage.retention_months)
    identity_cutoff = months_ago(settings.storage.identity_retention_months)
    newsletters = repo.rows(
        (
            "SELECT id,paths_json FROM newsletters n WHERE created_at<? AND status='rende"
            "red' AND NOT EXISTS(SELECT 1 FROM deliveries d WHERE d.newsletter_id=n.id AN"
            "D d.status!='sent')"
        ),
        (cutoff,),
    )
    old_ids = {row["id"] for row in newsletters}
    candidates = repo.rows(
        "SELECT a.*,v.snapshot_json FROM articles a JOIN article_versions v "
        "ON v.id=a.current_version WHERE purged=0 AND NOT EXISTS("
        "SELECT 1 FROM evaluations e JOIN article_versions av ON e.version_id=av.id "
        "WHERE av.article_id=a.id AND e.status IN ('pending','error') "
        "AND (? IS NULL OR e.cache_key=?))",
        (repo.state("active_evaluation_cache"), repo.state("active_evaluation_cache")),
    )
    purge = []
    for article in candidates:
        publication = (
            json.loads(article["snapshot_json"]).get("published_at") or article["first_seen"]
        )
        memberships = repo.rows(
            "SELECT newsletter_id FROM newsletter_items WHERE article_id=?", (article["id"],)
        )
        if publication < cutoff and all(row["newsletter_id"] in old_ids for row in memberships):
            purge.append(article["id"])
    identities = repo.rows(
        (
            "SELECT id FROM articles WHERE purged=1 AND last_seen<? AND NOT EXISTS(SELECT"
            " 1 FROM newsletter_items n WHERE n.article_id=articles.id)"
        ),
        (identity_cutoff,),
    )
    if not dry_run:
        with repo.db:
            for newsletter in newsletters:
                i = newsletter["id"]
                repo.db.execute("DELETE FROM deliveries WHERE newsletter_id=?", (i,))
                repo.db.execute(
                    "INSERT OR IGNORE INTO runtime_state "
                    "SELECT 'issued:'||article_id,'true',? "
                    "FROM newsletter_items WHERE newsletter_id=?",
                    (utcnow(), i),
                )
                repo.db.execute("DELETE FROM newsletter_items WHERE newsletter_id=?", (i,))
                repo.db.execute(
                    "UPDATE curations SET newsletter_id=NULL WHERE newsletter_id=?", (i,)
                )
                repo.db.execute("DELETE FROM newsletters WHERE id=?", (i,))
            for article_id in purge:
                repo.db.execute(
                    "UPDATE articles SET current_version=NULL,purged=1 WHERE id=?", (article_id,)
                )
                repo.db.execute("DELETE FROM article_versions WHERE article_id=?", (article_id,))
            for row in identities:
                repo.db.execute("DELETE FROM article_sources WHERE article_id=?", (row["id"],))
                repo.db.execute("DELETE FROM runtime_state WHERE key=?", ("issued:" + row["id"],))
                repo.db.execute("DELETE FROM articles WHERE id=?", (row["id"],))
        # Unlink only database-known files under the configured output root.
        for newsletter in newsletters:
            for filename in json.loads(newsletter["paths_json"]).values():
                path = Path(filename).resolve()
                if path.is_relative_to(settings.output_path(config).resolve()):
                    path.unlink(missing_ok=True)
        repo.set_state("last_cleanup", utcnow())
    return {
        "status": "succeeded",
        "dry_run": dry_run,
        "newsletters": len(newsletters),
        "article_contents": len(purge),
        "identity_markers": len(identities),
    }


def import_legacy(repo: Repository, source: Path, *, dry_run: bool, jsonl: bool = False) -> Record:
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if source.resolve() == repo.path.resolve():
        raise AppError(
            "Quelldatenbank und Ziel müssen verschieden sein.", category="configuration", code=2
        )
    already = repo.one("SELECT * FROM imports WHERE fingerprint=?", (digest,))
    if already:
        return {"status": "skipped", "already_imported": True, "count": already["count"]}
    if jsonl:
        records = [
            json.loads(line)
            for line in source.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    else:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as legacy:
            legacy.row_factory = sqlite3.Row
            columns = {r[1] for r in legacy.execute("PRAGMA table_info(news_articles)")}
            if not {"source", "title", "content", "link", "hash"} <= columns:
                raise AppError("Unbekanntes Legacy-Schema.", category="migration", code=2)
            records = [dict(r) for r in legacy.execute("SELECT * FROM news_articles")]
    prepared: list[Article] = []
    problems: list[Record] = []
    relevance: dict[str, int] = {"true": 0, "false": 0, "unknown": 0}
    source_configs: dict[str, SourceConfig] = {}
    for index, row in enumerate(records):
        try:
            if not isinstance(row, dict) or not row.get("title") or not row.get("link"):
                raise ValueError("Missing article fields")
            name = str(row.get("source") or "Legacy")
            source_id = "legacy-" + fingerprint(name)[:12]
            # Include old hash in identity to preserve distinct Málaga titles with one listing URL.
            legacy_hash = str(row.get("hash") or fingerprint(row))
            url = canonical_url(str(row["link"]))
            source_configs[source_id] = SourceConfig(
                id=source_id, name=name, url=url, enabled=False
            )
            date = timestamp(row.get("date_published"))
            if row.get("date_published") and date is None:
                problems.append({"row": index, "category": "uncertain_publication_time"})
            value = str(row.get("relevant", "")).lower()
            label = (
                "true"
                if value in {"true", "1", "yes"}
                else "false"
                if value in {"false", "0", "no"}
                else "unknown"
            )
            relevance[label] += 1
            prepared.append(
                Article(
                    source_id=source_id,
                    title=str(row["title"]),
                    content=plain_text(str(row.get("content") or "")),
                    url=url,
                    lang=str(row.get("lang") or "en"),
                    guid=legacy_hash,
                    legacy_hash=legacy_hash,
                    legacy_relevant=True
                    if label == "true"
                    else False
                    if label == "false"
                    else None,
                    legacy_published_raw=str(row.get("date_published") or ""),
                    legacy_extracted_raw=str(row.get("date_extracted") or ""),
                    title_en=row.get("title_en"),
                    published_at=date,
                )
            )
        except (ValueError, KeyError, TypeError):
            problems.append({"row": index, "category": "invalid_record"})
    count = len({(a.source_id, a.legacy_hash) for a in prepared})
    if not dry_run:
        # One transaction encloses the import; avoid helpers that commit independently.
        with repo.db:
            for s in source_configs.values():
                repo.db.execute(
                    "INSERT OR IGNORE INTO sources(id,config_json) VALUES(?,?)",
                    (s.id, s.model_dump_json()),
                )
            for a in prepared:
                article_id = "article-legacy-" + fingerprint([a.source_id, a.legacy_hash])
                version_id = fingerprint([article_id, fingerprint([a.title, a.content, a.lang])])
                # Preserve old record identity, including distinct stories on a shared listing.
                repo.db.execute(
                    (
                        "INSERT OR IGNORE INTO articles(id,canonical_key,source_id,curren"
                        "t_version,first_seen,last_seen,historical) VALUES(?,?,?,?,?,?,1)"
                    ),
                    (
                        article_id,
                        "legacy:" + fingerprint([a.source_id, a.legacy_hash]),
                        a.source_id,
                        version_id,
                        a.fetched_at,
                        a.fetched_at,
                    ),
                )
                repo.db.execute(
                    "INSERT OR IGNORE INTO article_versions VALUES(?,?,?,?,?)",
                    (
                        version_id,
                        article_id,
                        fingerprint([a.title, a.content, a.lang]),
                        a.model_dump_json(),
                        a.fetched_at,
                    ),
                )
                repo.db.execute(
                    "INSERT OR IGNORE INTO article_sources VALUES(?,?,?,?,?,?)",
                    (
                        article_id,
                        a.source_id,
                        fingerprint([a.source_id, a.guid]),
                        a.url,
                        a.fetched_at,
                        a.fetched_at,
                    ),
                )
            repo.db.execute("INSERT INTO imports VALUES(?,?,?)", (digest, utcnow(), count))
    return {
        "status": "succeeded",
        "dry_run": dry_run,
        "records": len(records),
        "importable": count,
        "duplicates": len(prepared) - count,
        "problems": problems,
        "legacy_relevance": relevance,
        "historical": True,
    }
