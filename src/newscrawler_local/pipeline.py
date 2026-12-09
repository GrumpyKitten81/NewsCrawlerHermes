"""One restartable processing core for CLI, service and Hermes."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event

import httpx

from newscrawler_local.delivery.outbox import flush
from newscrawler_local.evaluation import PROMPT_VERSION, SYSTEM, batches, evaluate
from newscrawler_local.inference.secrets import strata_key
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError, Record, RunResult, fingerprint
from newscrawler_local.refinement import refine
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.runtime.locking import exclusive
from newscrawler_local.settings import Settings
from newscrawler_local.sources.dispatcher import PreparedSource, prepare, revisions
from newscrawler_local.sources.http import fetch
from newscrawler_local.sources.registry import SourceConfig


def load_profile(settings: Settings, config: Path) -> str:
    try:
        path = settings.profile_path(config)
        if path.stat().st_size > 32000:
            raise ValueError("Profile too large")
        profile = path.read_text(encoding="utf-8").strip()
        if len(profile) < 20 or "PLACEHOLDER" in profile:
            raise ValueError("Incomplete profile")
        return profile
    except (OSError, ValueError, RuntimeError) as exc:
        raise AppError(
            "Interest profile is missing, too large, or incomplete.",
            category="configuration",
            code=2,
        ) from exc


def crawl(
    repo: Repository,
    run_id: str,
    source: SourceConfig,
    settings: Settings,
    client: httpx.Client,
    deadline: Deadline,
    parser: PreparedSource,
) -> tuple[int, int]:
    previous = repo.one("SELECT * FROM sources WHERE id=?", (source.id,)) or {}
    headers = {"User-Agent": "NewsCrawlerLocal/0.1 (+local personal news reader)"}
    if previous.get("etag"):
        headers["If-None-Match"] = previous["etag"]
    if previous.get("last_modified"):
        headers["If-Modified-Since"] = previous["last_modified"]
    for attempt in range(settings.http.max_retries + 1):
        try:
            data, response_headers = fetch(
                client,
                source.url,
                headers,
                deadline,
                settings.http.max_bytes,
                settings.http.timeout_seconds,
            )
            if data is None:
                repo.source_result(run_id, source.id, 0, None, response_headers)
                return 0, 0
            articles = parser.parse(
                data,
                settings.http.max_articles_per_source,
                base_url=response_headers.get("_response_url"),
            )
            new = 0
            for article in articles:
                deadline.remaining()
                article_id, version_id, changed, match, representative = repo.ingest(article)
                new += int(changed)
                repo.trace(
                    run_id,
                    article_id,
                    source.id,
                    "fetch",
                    "fetched_new"
                    if match == "new"
                    else "exact_duplicate"
                    if match == "duplicate"
                    else "updated_known"
                    if changed
                    else "known_unchanged",
                    version_id=version_id,
                    detail={"representative_article_id": representative} if representative else None,
                )
            # Commit validators only after a response has been successfully parsed and stored.
            repo.source_result(run_id, source.id, len(articles), None, response_headers)
            return len(articles), new
        except AppError as exc:
            if exc.category != "source_http_retryable" or attempt == settings.http.max_retries:
                repo.source_result(run_id, source.id, 0, exc.category)
                raise
            deadline.wait(2**attempt)
    raise AssertionError("Unreachable")


def run_pipeline(
    settings: Settings,
    config: Path,
    *,
    source_ids: list[str] | None = None,
    request_id: str | None = None,
    delivery: str = "configured",
    trigger: str = "cli",
    stop: Event | None = None,
    transport: httpx.BaseTransport | None = None,
    resume_id: str | None = None,
    fetch_sources: bool = True,
) -> RunResult:
    data = settings.data_path(config)
    deadline = Deadline(settings.runtime.run_timeout_seconds, stop)
    sources = {
        s.id: s
        for s in settings.sources
        if s.enabled and (source_ids is None or s.id in source_ids)
    }
    if source_ids and set(source_ids) - sources.keys():
        raise AppError("Unknown or disabled source.", category="configuration", code=2)
    if not sources:
        raise AppError(
            (
                "No sources activated. Add sources in config.toml; "
                "examples are available under source_templates/."
            ),
            category="configuration",
            code=2,
        )
    directory = settings.resolve(settings.plugins.directory, config)
    prepared = {key: prepare(source, directory) for key, source in sources.items()}
    parser_revisions = revisions(settings.sources, prepared, directory)
    with exclusive(data), Repository(data / "newscrawler.sqlite3") as repo:
        repo.recover()
        if resume_id:
            old = repo.one("SELECT * FROM runs WHERE id=?", (resume_id,))
            if not old or old["status"] not in {"failed", "partial", "interrupted"}:
                raise AppError(
                    "Only failed, partial, or interrupted runs are resumable.",
                    category="configuration",
                    code=2,
                )
            trigger = "resume:" + resume_id
        if request_id:
            previous = repo.one(
                "SELECT id,status,result_json FROM runs WHERE request_id=?", (request_id,)
            )
            if previous:
                return RunResult(run_id=previous["id"], status="skipped", code=20)
        from newscrawler_local.maintenance import cleanup

        last_cleanup = repo.state("last_cleanup")
        if not last_cleanup or datetime.now(UTC) - datetime.fromisoformat(
            last_cleanup
        ) >= timedelta(days=7):
            cleanup(repo, settings, config, dry_run=False)
        repo.register_sources(list(sources.values()), parser_revisions=parser_revisions)
        run_id = repo.start_run(request_id, trigger, fingerprint(settings.model_dump()))
        result = RunResult(run_id=run_id)
        logging.info("run=%s started sources=%d", run_id, len(sources))
        strata: StrataClient | None = None
        smtp_enabled = settings.smtp.enabled and delivery != "none"
        exported_ids: list[str] = []
        cache_key: str | None = None
        try:
            errors, exports = flush(
                repo,
                settings.output_path(config),
                list(settings.output.formats),
                deadline,
                smtp=smtp_enabled,
            )
            result.errors.extend(errors)
            exported_ids.extend(exports)
            profile = load_profile(settings, config)
            cache_key = fingerprint(
                {
                    "profile": profile,
                    "rules": {s.id: s.rules for s in settings.sources},
                    "parsers": parser_revisions,
                    "model": settings.inference.model,
                    "model_revision": settings.inference.model_revision,
                    "reasoning_effort": settings.inference.reasoning_effort,
                    "endpoint": settings.inference.base_url,
                    "provider": settings.inference.provider,
                    "format": settings.inference.output_mode,
                    "prompt": PROMPT_VERSION,
                }
            )
            if fetch_sources:
                with httpx.Client(
                    follow_redirects=True,
                    max_redirects=settings.http.max_redirects,
                    trust_env=False,
                    transport=transport,
                ) as http:
                    for source in sources.values():
                        deadline.remaining()
                        try:
                            fetched, new = crawl(
                                repo, run_id, source, settings, http, deadline, prepared[source.id]
                            )
                            result.counts.fetched += fetched
                            result.counts.new += new
                            logging.info(
                                "run=%s source=%s fetched=%d new=%d",
                                run_id,
                                source.id,
                                fetched,
                                new,
                            )
                        except AppError as exc:
                            if exc.category in {"deadline", "interrupted"}:
                                raise
                            result.errors.append(
                                {
                                    "category": exc.category,
                                    "source_id": source.id,
                                    "message": str(exc),
                                }
                            )
            pending = repo.ensure_evaluations(
                cache_key, list(sources), settings.runtime.max_pending_articles
            )
            candidates = repo.candidates(
                cache_key, list(sources), settings.runtime.max_pending_articles
            )
            if pending or candidates:
                strata = StrataClient(
                    settings.inference, strata_key(settings, config), deadline, transport
                )
            if pending and strata:
                for source in sources.values():
                    rows = [r for r in pending if r["source_id"] == source.id]
                    overhead = len(SYSTEM) + len(profile) + len(source.rules) + 500
                    for batch in batches(
                        rows,
                        max_articles=settings.inference.max_batch_articles,
                        max_chars=settings.inference.max_input_chars,
                        overhead=overhead,
                    ):
                        deadline.remaining()
                        try:
                            decisions = evaluate(strata, batch, profile, source.rules)
                            logging.info(
                                "run=%s source=%s evaluated_batch=%d", run_id, source.id, len(batch)
                            )
                            for row in batch:
                                relevant = decisions[row["article_id"]]
                                repo.evaluation(
                                    [row["version_id"]],
                                    cache_key,
                                    "relevant" if relevant else "irrelevant",
                                )
                                repo.trace(
                                    run_id,
                                    str(row["article_id"]),
                                    source.id,
                                    "screening",
                                    "relevant" if relevant else "irrelevant",
                                    version_id=str(row["version_id"]),
                                )
                                result.counts.evaluated += 1
                                result.counts.relevant += int(relevant)
                        except AppError as exc:
                            repo.evaluation(
                                [r["version_id"] for r in batch], cache_key, "error", exc.category
                            )
                            for r in batch:
                                repo.trace(
                                    run_id,
                                    str(r["article_id"]),
                                    source.id,
                                    "screening",
                                    "evaluation_error",
                                    version_id=str(r["version_id"]),
                                    reason=exc.category,
                                )
                            if exc.code == 2 or exc.category in {"deadline", "interrupted"}:
                                raise
                            result.errors.append(
                                {
                                    "category": exc.category,
                                    "source_id": source.id,
                                    "message": str(exc),
                                }
                            )
            candidates = repo.candidates(
                cache_key, list(sources), settings.runtime.max_pending_articles
            )
            if candidates and strata:
                kept, curation_outcomes = refine(
                    strata, candidates, profile, settings.output.max_per_source
                )
                candidate_index = {
                    str(c["article_id"]): (str(c["version_id"]), str(c["source_id"]))
                    for c in candidates
                }
                for outcome in curation_outcomes:
                    article_id = str(outcome["article_id"])
                    version_id, source_id = candidate_index.get(
                        article_id, (None, str(outcome.get("source_id") or ""))
                    )
                    repo.trace(
                        run_id,
                        article_id,
                        source_id,
                        "curation",
                        str(outcome["outcome"]),
                        version_id=version_id,
                        detail={
                            key: outcome[key] for key in ("round",) if key in outcome
                        }
                        or None,
                    )
                for rank, article_id in enumerate(kept, 1):
                    version_id, source_id = candidate_index[article_id]
                    repo.trace(
                        run_id,
                        article_id,
                        source_id,
                        "curation",
                        "selected",
                        version_id=version_id,
                        detail={"rank": rank},
                    )
                diagnostics: list[Record] = []
                if settings.output.include_rejected:
                    rejected = repo.rows(
                        (
                            "SELECT t.outcome,t.reason,v.snapshot_json FROM run_trace t LE"
                            "FT JOIN article_versions v ON v.id=t.version_id WHERE t.run_i"
                            "d=? AND t.stage='terminal' AND t.outcome IN ('irrelevant','ro"
                            "und_excluded','final_excluded','quota_excluded') ORDER BY t.a"
                            "rticle_id"
                        ),
                        (run_id,),
                    )
                    for row in rejected[:20]:
                        entry = {
                            "title": json.loads(row["snapshot_json"])["title"]
                            if row["snapshot_json"]
                            else "(unavailable)",
                            "status": str(row["outcome"]),
                        }
                        if row["reason"]:
                            entry["reason"] = str(row["reason"])
                        diagnostics.append(entry)
                    if len(rejected) > 20:
                        diagnostics.append(
                            {
                                "title": f"+{len(rejected) - 20} more; see `diagnose run`",
                                "status": "truncated",
                            }
                        )
                newsletter_id = repo.create_newsletter(
                    run_id,
                    candidates,
                    kept,
                    cache_key,
                    sources,
                    settings.smtp.model_dump() if smtp_enabled else None,
                    diagnostics,
                )
                result.counts.selected = len(kept)
                if newsletter_id:
                    exported_ids.append(newsletter_id)
            errors, exports = flush(
                repo,
                settings.output_path(config),
                list(settings.output.formats),
                deadline,
                smtp=smtp_enabled,
            )
            result.errors.extend(errors)
            exported_ids.extend(exports)
            if exported_ids:
                newsletter = repo.newsletter(exported_ids[-1])
                if newsletter:
                    states = repo.rows(
                        "SELECT status FROM deliveries WHERE newsletter_id=?", (newsletter["id"],)
                    )
                    result.newsletter = {
                        "id": newsletter["id"],
                        "render_status": newsletter["status"],
                        "files": json.loads(newsletter["paths_json"]),
                        "smtp_status": [r["status"] for r in states] if states else "disabled",
                    }
            if any(e.get("code") == 2 for e in result.errors):
                result.code = 2
            elif any(e["category"].startswith("inference") for e in result.errors):
                result.code = 30
            elif any(
                e["category"].startswith("delivery") or e["category"] == "configuration"
                for e in result.errors
            ):
                result.code = 40
            elif result.errors:
                result.code = 10
            result.status = "partial" if result.errors else "succeeded"
        except AppError as exc:
            result.errors.append({"category": exc.category, "message": str(exc)})
            result.code = exc.code
            result.status = (
                "interrupted" if exc.category in {"interrupted", "deadline"} else "failed"
            )
        except KeyboardInterrupt:
            result.status = "interrupted"
            result.code = 1
            result.errors.append(
                {
                    "category": "interrupted",
                    "message": "Processing interrupted; open work is preserved.",
                }
            )
        except Exception:
            result.status = "failed"
            result.code = 1
            result.errors.append(
                {
                    "category": "runtime",
                    "message": "Unexpected program error; check the saved run state.",
                }
            )
            if logging.getLogger().isEnabledFor(logging.DEBUG):
                logging.exception("run=%s unexpected processing failure", run_id)
        except BaseException:
            result.status = "interrupted"
            result.code = 1
            result.errors.append(
                {
                    "category": "interrupted",
                    "message": "Process unexpectedly interrupted; pending work is retained.",
                }
            )
            raise
        finally:
            if strata:
                strata.close()
            try:
                if cache_key:
                    repo.finalize_trace(run_id, cache_key)
                result.trace = repo.trace_counts(run_id) or None
            except Exception:
                logging.exception("run=%s decision trace finalization failed", run_id)
            repo.finish_run(result)
            logging.info(
                "run=%s status=%s code=%d selected=%d",
                run_id,
                result.status,
                result.code,
                result.counts.selected,
            )
        return result
