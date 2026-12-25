"""SQLite persistence. Every writer is called under the shared OS processing lock."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
import uuid
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path
from typing import Any

from newscrawler_local.models import AppError, Article, Record, RunResult, fingerprint, utcnow
from newscrawler_local.sources.registry import SourceConfig

APPLICATION_ID = 0x4E43524C
SCHEMA_VERSION = 2

MIGRATION_FILES = {1: "001_initial.sql", 2: "002_run_trace.sql"}


def migration_sql() -> str:
    return (
        files("newscrawler_local.migrations")
        .joinpath(MIGRATION_FILES[1])
        .read_text(encoding="utf-8")
    )


def migration_sql_for(version: int) -> str:
    return (
        files("newscrawler_local.migrations")
        .joinpath(MIGRATION_FILES[version])
        .read_text(encoding="utf-8")
    )


class Repository:
    def __init__(self, path: Path, *, readonly: bool = False):
        if not path.is_file():
            raise AppError("Database missing. Run init first.", category="configuration", code=2)
        self.path = path
        self.db = sqlite3.connect(
            path.resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw"), uri=True, timeout=5
        )
        self.db.row_factory = sqlite3.Row
        try:
            if self.db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                raise AppError(
                    "Unknown database; no NewsCrawler schema.", category="database", code=2
                )
            current_version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if current_version == 1 and not readonly:
                self._apply_upgrade(1)
                current_version = 2
            if current_version != SCHEMA_VERSION:
                raise AppError(
                    "Unsupported schema version; run a writable command (for example "
                    "\"newscrawler-local cleanup --dry-run\") to apply the schema update.",
                    category="database",
                    code=2,
                )
            for version in (1, 2):
                expected = hashlib.sha256(migration_sql_for(version).encode()).hexdigest()
                row = self.db.execute(
                    "SELECT checksum FROM schema_migrations WHERE version=?", (version,)
                ).fetchone()
                if row is None or row[0] != expected:
                    raise AppError(
                        "Schema checksum does not match.", category="database", code=2
                    )
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA busy_timeout=5000")
            if not readonly:
                self.db.execute("PRAGMA journal_mode=WAL")
                self.db.execute("PRAGMA synchronous=FULL")
        except BaseException:
            self.db.close()
            raise

    @staticmethod
    def upgrade_if_needed(path: Path) -> None:
        if not path.exists():
            return
        with closing(sqlite3.connect(path)) as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 1:
                sql = migration_sql_for(2)
                db.executescript(f"BEGIN IMMEDIATE;\n{sql}")
                db.execute(
                    "INSERT INTO schema_migrations(version,applied_at,checksum) VALUES(?,?,?)",
                    (2, utcnow(), hashlib.sha256(sql.encode()).hexdigest()),
                )
                db.execute("PRAGMA user_version=2")
            db.commit()

    def _apply_upgrade(self, from_version: int) -> None:
        sql = migration_sql_for(from_version + 1)
        checksum = hashlib.sha256(sql.encode()).hexdigest()
        with self.db:
            self.db.executescript(f"BEGIN IMMEDIATE;\n{sql}")
            self.db.execute(
                "INSERT INTO schema_migrations(version,applied_at,checksum) VALUES(?,?,?)",
                (from_version + 1, utcnow(), checksum),
            )
            self.db.execute(f"PRAGMA user_version={from_version + 1}")

    @staticmethod
    def initialize(path: Path) -> None:
        if path.exists():
            with Repository(path):
                return
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Exclusive creation prevents accidentally adopting unrelated SQLite files.
        with path.open("xb"):
            pass
        path.chmod(0o600)
        db = sqlite3.connect(path)
        sql = migration_sql() + migration_sql_for(2)
        checksums = {
            version: hashlib.sha256(migration_sql_for(version).encode()).hexdigest()
            for version in (1, 2)
        }
        try:
            db.executescript(
                f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA application_id={APPLICATION_ID};\n"
                f"PRAGMA user_version={SCHEMA_VERSION};"
            )
            for version, checksum in checksums.items():
                db.execute(
                    "INSERT INTO schema_migrations VALUES(?,?,?)", (version, utcnow(), checksum)
                )
            db.commit()
        except BaseException:
            db.rollback()
            db.close()
            path.unlink(missing_ok=True)
            raise
        finally:
            db.close()

    def __enter__(self) -> Repository:
        return self

    def __exit__(self, *args: object) -> None:
        self.db.close()

    def rows(self, sql: str, parameters: Sequence[Any] = ()) -> list[Record]:
        return [dict(row) for row in self.db.execute(sql, parameters).fetchall()]

    def one(self, sql: str, parameters: Sequence[Any] = ()) -> Record | None:
        rows = self.rows(sql, parameters)
        return rows[0] if rows else None

    def state(self, key: str, default: Any = None) -> Any:
        row = self.one("SELECT value_json FROM runtime_state WHERE key=?", (key,))
        return json.loads(row["value_json"]) if row else default

    def set_state(self, key: str, value: object) -> None:
        with self.db:
            self.db.execute(
                (
                    "INSERT INTO runtime_state VALUES(?,?,?) ON CONFLICT(key) DO UPDATE S"
                    "ET value_json=excluded.value_json,updated_at=excluded.updated_at"
                ),
                (key, json.dumps(value), utcnow()),
            )

    def register_sources(
        self, sources: list[SourceConfig], *, parser_revisions: dict[str, str] | None = None
    ) -> None:
        with self.db:
            for source in sources:
                payload = source.model_dump()
                if parser_revisions and source.id in parser_revisions:
                    payload["_parser_revision"] = parser_revisions[source.id]
                self.db.execute(
                    (
                        "INSERT INTO sources(id,config_json) VALUES(?,?) ON CONFLICT(id) "
                        "DO UPDATE SET etag=CASE WHEN sources.config_json=excluded.config_json "
                        "THEN sources.etag ELSE NULL END, "
                        "last_modified=CASE WHEN sources.config_json=excluded.config_json "
                        "THEN sources.last_modified ELSE NULL END, config_json=excluded.config_json"
                    ),
                    (source.id, json.dumps(payload, sort_keys=True)),
                )

    def recover(self) -> None:
        """Only safe after acquiring processing lock: no live writer can own these rows."""
        with self.db:
            self.db.execute(
                "UPDATE runs SET status='interrupted',finished_at=? WHERE status='running'",
                (utcnow(),),
            )
            self.db.execute(
                (
                    "UPDATE deliveries SET status='unknown',error='process_interrupted',u"
                    "pdated_at=? WHERE status='sending'"
                ),
                (utcnow(),),
            )

    def start_run(self, request_id: str | None, trigger: str, config_hash: str) -> str:
        run_id = "run-" + uuid.uuid4().hex
        with self.db:
            self.db.execute(
                (
                    "INSERT INTO runs(id,request_id,trigger,started_at,status,config_hash"
                    ",result_json) VALUES(?,?,?,?,?,?,?)"
                ),
                (run_id, request_id, trigger, utcnow(), "running", config_hash, "{}"),
            )
        return run_id

    def finish_run(self, result: RunResult) -> None:
        with self.db:
            self.db.execute(
                "UPDATE runs SET status=?,finished_at=?,result_json=? WHERE id=?",
                (result.status, utcnow(), json.dumps(result.public()), result.run_id),
            )

    def source_result(
        self,
        run_id: str,
        source_id: str,
        count: int,
        error: str | None,
        headers: dict[str, str] | None = None,
    ) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO run_sources VALUES(?,?,?,?,?)",
                (run_id, source_id, "error" if error else "succeeded", count, error),
            )
            if error:
                self.db.execute("UPDATE sources SET last_error=? WHERE id=?", (error, source_id))
            else:
                headers = headers or {}
                self.db.execute(
                    (
                        "UPDATE sources SET etag=COALESCE(?,etag),last_modified=COALESCE("
                        "?,last_modified),last_success=?,last_error=NULL WHERE id=?"
                    ),
                    (headers.get("etag"), headers.get("last-modified"), utcnow(), source_id),
                )

    def ingest(
        self, article: Article, *, historical: bool = False
    ) -> tuple[str, str, bool, str, str | None]:
        fallback_key = fingerprint([article.source_id, " ".join(article.title.casefold().split())])
        canonical_key = (
            article.url if article.identity_kind == "url" else "fallback:" + fallback_key
        )
        identity = fingerprint([article.source_id, article.guid or canonical_key])
        content_hash = fingerprint([article.title, article.content, article.lang])
        existing = self.one(
            (
                "SELECT a.* FROM article_sources s JOIN articles a ON a.id=s.article_id W"
                "HERE s.source_id=? AND s.identity=?"
            ),
            (article.source_id, identity),
        )
        match = "known" if existing else None
        representative: str | None = None
        if existing is None:
            existing = self.one("SELECT * FROM articles WHERE canonical_key=?", (canonical_key,))
            if existing:
                match = "known"
        matched_by_content = False
        if existing is None and article.content:
            existing = self.one(
                "SELECT a.* FROM article_versions v JOIN articles a ON a.id=v.article_id "
                "WHERE v.content_hash=? ORDER BY a.first_seen,a.id LIMIT 1",
                (content_hash,),
            )
            if existing:
                matched_by_content, representative = True, str(existing["id"])
        if existing is None:
            match = "new"
        elif matched_by_content:
            match = "duplicate"
        else:
            match, representative = "known", None
        article_id = str(existing["id"]) if existing else "article-" + uuid.uuid4().hex
        version_id = fingerprint([article_id, content_hash])
        stored = self.one("SELECT snapshot_json FROM article_versions WHERE id=?", (version_id,))
        new = stored is None
        display_source = (
            json.loads(stored["snapshot_json"])["source_id"] if stored else article.source_id
        )
        with self.db:
            if existing is None:
                self.db.execute(
                    (
                        "INSERT INTO articles(id,canonical_key,source_id,first_seen,last_"
                        "seen,historical) VALUES(?,?,?,?,?,?)"
                    ),
                    (
                        article_id,
                        canonical_key,
                        article.source_id,
                        article.fetched_at,
                        article.fetched_at,
                        int(historical),
                    ),
                )
            self.db.execute(
                (
                    "INSERT INTO article_sources VALUES(?,?,?,?,?,?) ON CONFLICT(source_i"
                    "d,identity) DO UPDATE SET last_seen=excluded.last_seen,original_url="
                    "excluded.original_url"
                ),
                (
                    article_id,
                    article.source_id,
                    identity,
                    article.url,
                    article.fetched_at,
                    article.fetched_at,
                ),
            )
            self.db.execute(
                "UPDATE articles SET last_seen=? WHERE id=?", (article.fetched_at, article_id)
            )
            if not (existing and existing["purged"]):
                self.db.execute(
                    "INSERT OR IGNORE INTO article_versions VALUES(?,?,?,?,?)",
                    (
                        version_id,
                        article_id,
                        content_hash,
                        article.model_dump_json(),
                        article.fetched_at,
                    ),
                )
                self.db.execute(
                    "UPDATE articles SET current_version=?,source_id=? WHERE id=?",
                    (version_id, display_source, article_id),
                )
        return (
            article_id,
            version_id,
            new and not bool(existing and existing["purged"]),
            match,
            representative,
        )

    def ensure_evaluations(self, cache_key: str, source_ids: list[str], limit: int) -> list[Record]:
        if not source_ids:
            return []
        marks = ",".join("?" for _ in source_ids)
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO evaluations(version_id,cache_key,status,updated_at) "
                "SELECT a.current_version,?,'pending',? FROM articles a "
                f"WHERE historical=0 AND purged=0 AND source_id IN ({marks}) "
                "AND current_version IS NOT NULL "
                "AND NOT EXISTS(SELECT 1 FROM runtime_state rt WHERE rt.key='issued:'||a.id) "
                "AND NOT EXISTS(SELECT 1 FROM newsletter_items n "
                "WHERE n.article_id=a.id)",
                (cache_key, utcnow(), *source_ids),
            )
        self.set_state("active_evaluation_cache", cache_key)
        return self.rows(
            "SELECT a.id AS article_id,a.source_id,v.id AS version_id,v.snapshot_json,e.status "
            "FROM articles a JOIN article_versions v ON v.id=a.current_version "
            "JOIN evaluations e ON e.version_id=v.id AND e.cache_key=? "
            "WHERE a.historical=0 AND a.purged=0 AND e.status IN ('pending','error') "
            "AND NOT EXISTS(SELECT 1 FROM runtime_state rt WHERE rt.key='issued:'||a.id) "
            f"AND a.source_id IN ({marks}) AND NOT EXISTS(SELECT 1 FROM newsletter_items n "
            "WHERE n.article_id=a.id) ORDER BY a.first_seen,a.id LIMIT ?",
            (cache_key, *source_ids, limit),
        )

    def evaluation(
        self, versions: list[str], cache_key: str, status: str, error: str | None = None
    ) -> None:
        with self.db:
            for version in versions:
                self.db.execute(
                    (
                        "UPDATE evaluations SET status=?,error=?,attempts=attempts+1,upda"
                        "ted_at=? WHERE version_id=? AND cache_key=?"
                    ),
                    (status, error, utcnow(), version, cache_key),
                )

    def trace(
        self,
        run_id: str,
        article_id: str,
        source_id: str,
        stage: str,
        outcome: str,
        *,
        version_id: str | None = None,
        reason: str | None = None,
        detail: Record | None = None,
    ) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO run_trace VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    article_id,
                    version_id,
                    source_id,
                    stage,
                    outcome,
                    reason,
                    json.dumps(detail) if detail is not None else None,
                    utcnow(),
                ),
            )

    def finalize_trace(self, run_id: str, cache_key: str) -> None:
        """Derive exactly one run-scoped terminal state per fetched article.

        Every branch is machine-verifiable from stored rows; model-provided
        reasons do not exist and are never invented.
        """
        with self.db:
            self.db.execute(
                (
                    "INSERT OR REPLACE INTO run_trace"
                    "(run_id,article_id,version_id,source_id,stage,outcome,reason,detail_"
                    "json,created_at) "
                    "SELECT f.run_id,f.article_id,f.version_id,f.source_id,'terminal', "
                    "CASE "
                    "WHEN c.outcome IS NOT NULL THEN c.outcome "
                    "WHEN s.outcome IS NOT NULL THEN s.outcome "
                    "WHEN cur.kept=1 THEN 'previously_selected' "
                    "WHEN cur.kept=0 THEN 'previously_excluded' "
                    "WHEN i.article_id IS NOT NULL THEN 'already_issued' "
                    "WHEN e.status='irrelevant' THEN 'cached_irrelevant' "
                    "WHEN e.status='relevant' THEN 'cached_relevant' "
                    "WHEN e.status='error' THEN 'cached_error' "
                    "ELSE 'pending_next_run' END, "
                    "COALESCE(s.reason,c.reason,NULL), "
                    "JSON_OBJECT('screening',COALESCE(s.outcome,'none'),'curation',COALESCE("
                    "c.outcome,'none')), datetime('now') "
                    "FROM run_trace f "
                    "LEFT JOIN run_trace c ON c.run_id=f.run_id AND c.article_id=f.article_"
                    "id AND c.stage='curation' "
                    "LEFT JOIN run_trace s ON s.run_id=f.run_id AND s.article_id=f.article_"
                    "id AND s.stage='screening' "
                    "LEFT JOIN curations cur ON cur.version_id=f.version_id AND cur.cache_k"
                    "ey=? "
                    "LEFT JOIN evaluations e ON e.version_id=f.version_id AND e.cache_key=? "
                    "LEFT JOIN (SELECT article_id FROM newsletter_items UNION SELECT subs"
                    "tr(key,8) FROM runtime_state WHERE key LIKE 'issued:%') i "
                    "ON i.article_id=f.article_id "
                    "WHERE f.stage='fetch' AND f.run_id=?"
                ),
                (cache_key, cache_key, run_id),
            )

    def trace_counts(self, run_id: str) -> Record:
        rows = self.rows(
            "SELECT outcome,count(*) AS count FROM run_trace WHERE run_id=? AND "
            "stage='terminal' GROUP BY outcome ORDER BY count DESC",
            (run_id,),
        )
        return {row["outcome"]: row["count"] for row in rows}

    def trace_rows(self, run_id: str) -> list[Record]:
        return self.rows(
            "SELECT t.*,a.canonical_key,rs.original_url FROM run_trace t "
            "JOIN articles a ON a.id=t.article_id "
            "LEFT JOIN article_sources rs ON rs.article_id=t.article_id "
            "WHERE t.run_id=? ORDER BY t.source_id,t.stage,t.article_id",
            (run_id,),
        )

    def article_disposition(self, ref: str) -> Record | None:
        article = self.one(
            "SELECT * FROM articles WHERE id=? OR canonical_key=?", (ref, ref)
        ) or self.one(
            "SELECT a.* FROM article_sources s JOIN articles a ON a.id=s.article_id "
            "WHERE s.original_url=? ORDER BY a.first_seen,a.id LIMIT 1",
            (ref,),
        )
        if not article:
            return None
        article_id = str(article["id"])
        return {
            "article": {
                k: article[k]
                for k in ("id", "canonical_key", "source_id", "first_seen", "last_seen")
            },
            "runs": self.rows(
                "SELECT t.run_id,t.stage,t.outcome,t.reason,t.detail_json,t.created_at,"
                "r.status AS run_status FROM run_trace t JOIN runs r ON r.id=t.run_id "
                "WHERE t.article_id=? ORDER BY r.started_at DESC,t.stage",
                (article_id,),
            ),
            "evaluations": self.rows(
                "SELECT version_id,cache_key,status,error,attempts,updated_at FROM "
                "evaluations WHERE version_id IN "
                "(SELECT id FROM article_versions WHERE article_id=?) "
                "ORDER BY updated_at DESC",
                (article_id,),
            ),
            "curations": self.rows(
                "SELECT version_id,cache_key,kept,newsletter_id FROM curations WHERE "
                "version_id IN (SELECT id FROM article_versions WHERE article_id=?)",
                (article_id,),
            ),
            "newsletters": self.rows(
                "SELECT newsletter_id,rank FROM newsletter_items WHERE article_id=?",
                (article_id,),
            ),
            "issued": self.one(
                "SELECT updated_at FROM runtime_state WHERE key=?", ("issued:" + article_id,)
            )
            is not None,
        }

    def candidates(self, cache_key: str, source_ids: list[str], limit: int) -> list[Record]:
        if not source_ids:
            return []
        marks = ",".join("?" for _ in source_ids)
        return self.rows(
            "SELECT a.id AS article_id,a.source_id,v.id AS version_id,v.snapshot_json "
            "FROM articles a JOIN article_versions v ON v.id=a.current_version "
            "JOIN evaluations e ON e.version_id=v.id AND e.cache_key=? "
            "WHERE a.historical=0 AND a.purged=0 AND e.status='relevant' "
            "AND NOT EXISTS(SELECT 1 FROM runtime_state rt WHERE rt.key='issued:'||a.id) "
            f"AND a.source_id IN ({marks}) AND NOT EXISTS(SELECT 1 FROM newsletter_items n "
            "WHERE n.article_id=a.id) AND NOT EXISTS(SELECT 1 FROM curations c "
            "WHERE c.version_id=v.id AND c.cache_key=e.cache_key) "
            "ORDER BY a.first_seen,a.id LIMIT ?",
            (cache_key, *source_ids, limit),
        )

    def rejection_diagnostics(
        self, run_id: str, sources: dict[str, SourceConfig]
    ) -> list[Record]:
        """Current-run decisions, including resumed articles not fetched this run.

        Screening and curation traces already exist before snapshot creation;
        terminal traces are finalized later. Never infer editorial reasons.
        """
        rows = self.rows(
            "SELECT t.article_id,t.version_id,t.source_id,t.stage,t.outcome,"
            "t.reason,v.snapshot_json FROM run_trace t "
            "LEFT JOIN article_versions v ON v.id=t.version_id "
            "WHERE t.run_id=? AND ((t.stage='screening' AND "
            "t.outcome IN ('irrelevant','evaluation_error')) OR "
            "(t.stage='curation' AND t.outcome IN "
            "('round_excluded','final_excluded','quota_excluded'))) "
            "ORDER BY t.source_id,t.stage,t.article_id",
            (run_id,),
        )
        diagnostics = []
        for row in rows:
            article = json.loads(row["snapshot_json"]) if row["snapshot_json"] else {}
            source = sources.get(row["source_id"])
            entry = {
                "article_id": row["article_id"],
                "source_name": source.name if source else row["source_id"],
                "title": article.get("title", "(unavailable)"),
                "url": article.get("url"),
                "stage": row["stage"],
                "status": row["outcome"],
            }
            if row["reason"]:
                entry["reason"] = row["reason"]
            diagnostics.append(entry)
        return diagnostics

    def create_newsletter(
        self,
        run_id: str,
        candidates: list[Record],
        selected_ids: list[str],
        cache_key: str,
        sources: dict[str, SourceConfig],
        smtp: Record | None,
        diagnostics: list[Record] | None = None,
    ) -> str | None:
        newsletter_id = "newsletter-" + uuid.uuid4().hex if selected_ids or diagnostics else None
        selected = {c["article_id"]: c for c in candidates}
        items = []
        for article_id in selected_ids:
            row = selected[article_id]
            article = json.loads(row["snapshot_json"])
            items.append(
                {
                    **article,
                    "article_id": article_id,
                    "version_id": row["version_id"],
                    "source_name": sources[row["source_id"]].name,
                }
            )
        with self.db:
            if newsletter_id:
                snapshot = {
                    "schema_version": "1.0",
                    "id": newsletter_id,
                    "created_at": utcnow(),
                    "profile_hash": cache_key,
                    "items": items,
                    "diagnostics": diagnostics or [],
                }
                self.db.execute(
                    (
                        "INSERT INTO newsletters(id,run_id,status,snapshot_json,created_a"
                        "t) VALUES(?,?,'ready',?,?)"
                    ),
                    (
                        newsletter_id,
                        run_id,
                        json.dumps(snapshot, ensure_ascii=False),
                        snapshot["created_at"],
                    ),
                )
                for rank, item in enumerate(items):
                    self.db.execute(
                        "INSERT OR IGNORE INTO runtime_state VALUES(?,?,?)",
                        ("issued:" + item["article_id"], "true", utcnow()),
                    )
                    self.db.execute(
                        "INSERT INTO newsletter_items VALUES(?,?,?,?)",
                        (newsletter_id, item["article_id"], item["version_id"], rank),
                    )
                for recipient in (smtp or {}).get("recipients", []):
                    delivery_id = "delivery-" + uuid.uuid4().hex
                    self.db.execute(
                        (
                            "INSERT INTO deliveries(id,newsletter_id,recipient,status,mes"
                            "sage_id,smtp_json,updated_at) VALUES(?,?,?,'pending',?,?,?)"
                        ),
                        (
                            delivery_id,
                            newsletter_id,
                            recipient,
                            f"<{delivery_id}@newscrawler.local>",
                            json.dumps(smtp),
                            utcnow(),
                        ),
                    )
            for row in candidates:
                self.db.execute(
                    "INSERT OR REPLACE INTO curations VALUES(?,?,?,?)",
                    (
                        row["version_id"],
                        cache_key,
                        int(row["article_id"] in selected_ids),
                        newsletter_id,
                    ),
                )
        return newsletter_id

    def newsletter(self, newsletter_id: str | None = None) -> Record | None:
        return (
            self.one("SELECT * FROM newsletters WHERE id=?", (newsletter_id,))
            if newsletter_id
            else self.one(
                "SELECT * FROM newsletters WHERE status='rendered' ORDER BY created_a"
                "t DESC,rowid DESC LIMIT 1"
            )
        )

    def rendered(self, newsletter_id: str, paths: Record | None, error: str | None = None) -> None:
        with self.db:
            self.db.execute(
                "UPDATE newsletters SET status=?,paths_json=?,error=? WHERE id=?",
                ("error" if error else "rendered", json.dumps(paths or {}), error, newsletter_id),
            )

    def delivery_state(self, delivery_id: str, status: str, error: str | None = None) -> None:
        with self.db:
            self.db.execute(
                "UPDATE deliveries SET status=?,error=?,attempts=attempts+?,"
                "updated_at=? WHERE id=?",
                (status, error, int(status == "sending"), utcnow(), delivery_id),
            )

    def status(self) -> Record:
        active = self.state("active_evaluation_cache")
        return {
            "latest_run": self.one(
                "SELECT * FROM runs ORDER BY started_at DESC,rowid DESC LIMIT 1"
            ),
            "evaluations": self.rows(
                "SELECT status,count(*) AS count FROM evaluations "
                "WHERE (? IS NULL OR cache_key=?) GROUP BY status",
                (active, active),
            ),
            "deliveries": self.rows(
                "SELECT status,count(*) AS count FROM deliveries GROUP BY status"
            ),
            "articles": self.one("SELECT count(*) AS count FROM articles"),
            "service": self.state("service"),
            "latest_newsletter": self.newsletter(),
        }

    def integrity(self) -> bool:
        return (
            self.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            and not self.db.execute("PRAGMA foreign_key_check").fetchall()
        )
