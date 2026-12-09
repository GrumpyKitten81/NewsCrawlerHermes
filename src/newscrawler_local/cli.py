"""Machine-readable CLI; diagnostics on stderr and exactly one JSON result."""

from __future__ import annotations

import argparse
import io
import json
import logging
import os
import sqlite3
import sys
from importlib.resources import files
from pathlib import Path

from newscrawler_local import __version__
from newscrawler_local.delivery.outbox import flush
from newscrawler_local.delivery.renderer import markdown, render
from newscrawler_local.maintenance import backup, cleanup, import_legacy, restore
from newscrawler_local.models import AppError, Record
from newscrawler_local.paths import AppPaths
from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.runtime.health import doctor
from newscrawler_local.runtime.locking import exclusive
from newscrawler_local.runtime.scheduler import service
from newscrawler_local.settings import ConfigurationError, Settings, load_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="newscrawler-local",
        description=(
            "Agent-first news curation with SQLite, configurable inference and optional SMTP."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config",
        type=Path,
        help="Explicit TOML file (otherwise NEWSCRAWLER_CONFIG or user directory)",
    )
    parser.add_argument("--data-dir", help="Override data directory")
    parser.add_argument("--profile-file", help="Override profile path")
    parser.add_argument("--strata-url", help="Override local Strata endpoint")
    parser.add_argument("--model", help="Override Strata model identifier")
    parser.add_argument("--verbose", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name: str, help: str) -> argparse.ArgumentParser:
        item = commands.add_parser(name, help=help)
        item.add_argument("--json", action="store_true", dest="as_json")
        return item

    command("paths", "Display effective paths without creating files")
    init = command("init", "Initialize configuration, profile and SQLite; preserve existing files")
    init.add_argument("--strata-env-file")
    init.add_argument("--strata-key-name", default="STRATA_API_KEY")
    doctor_cmd = command("doctor", "Check configuration, database and Strata")
    doctor_cmd.add_argument("--inference", action="store_true")
    run = command("run", "Run a complete news cycle")
    run.add_argument("--once", action="store_true", required=True)
    run.add_argument("--source", action="append", dest="source_ids")
    run.add_argument("--request-id")
    run.add_argument("--delivery", choices=["configured", "none"], default="configured")
    resume = command("resume", "Resume failed/open work without re-crawling")
    resume.add_argument("--run-id", required=True)
    resume.add_argument("--delivery", choices=["configured", "none"], default="configured")
    command("serve", "Start the built-in scheduler in the foreground")
    status_cmd = command("status", "Read runs, pending evaluations and delivery status")
    status_cmd.add_argument("--run-id")
    results = command("results", "Read persisted digest or export reproducibly")
    group = results.add_mutually_exclusive_group()
    group.add_argument("--latest", action="store_true")
    group.add_argument("--id")
    results.add_argument("--format", choices=["html", "markdown", "json"], default="markdown")
    results.add_argument("--output", type=Path)
    sources = commands.add_parser("sources", help="Source status")
    source_cmd = sources.add_subparsers(dest="source_command", required=True).add_parser("list")
    source_cmd.add_argument("--json", action="store_true", dest="as_json")
    deliveries = commands.add_parser(
        "deliveries", help="Inspect the outbox and retry selected deliveries"
    )
    dc = deliveries.add_subparsers(dest="delivery_command", required=True)
    for name in ("list", "flush", "retry"):
        item = dc.add_parser(name)
        item.add_argument("--json", action="store_true", dest="as_json")
        if name == "retry":
            item.add_argument("--id", required=True)
            item.add_argument(
                "--accept-duplicate-risk",
                action="store_true",
                help="Only after clarifying an unclear SMTP acceptance",
            )
    diagnose = commands.add_parser(
        "diagnose", help="Per-run article decision trace and per-article disposition"
    )
    dg = diagnose.add_subparsers(dest="diagnose_command", required=True)
    dgr = dg.add_parser("run", help="Export the decision trace of one run (no silent caps)")
    dgr.add_argument("--run-id")
    dgr.add_argument("--format", choices=["json", "csv"], default="json")
    dgr.add_argument("--output", type=Path, help="Write the full export to this file")
    dgr.add_argument("--json", dest="as_json", action="store_true")
    dga = dg.add_parser("article", help="Every recorded decision for one article (ID, URL, or key)")
    dga.add_argument("reference")
    dga.add_argument("--json", dest="as_json", action="store_true")
    clean = command("cleanup", "Apply retention rules")
    clean.add_argument("--dry-run", action="store_true")
    backups = command("backup", "Consistent SQLite, profile and export backup")
    backups.add_argument("--output", type=Path, required=True)
    restores = command("restore", "Restore verified backup to new data directory")
    restores.add_argument("--from", type=Path, required=True, dest="source")
    restores.add_argument("--output", type=Path, required=True)
    legacy = command("migrate-legacy", "Import historical SQLite or Cosmos-JSONL inventory")
    legacy.add_argument("--from", type=Path, required=True, dest="source")
    legacy.add_argument("--dry-run", action="store_true")
    legacy.add_argument("--jsonl", action="store_true")
    config = commands.add_parser("config", help="Check local configuration")
    check = config.add_subparsers(dest="config_command", required=True).add_parser("check")
    check.add_argument("--json", action="store_true", dest="as_json")
    return parser


def emit(payload: Record, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"schema_version": "1.0", **payload}, ensure_ascii=False))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))


def configuration_path(args: argparse.Namespace) -> Path:
    return (
        (
            args.config
            or Path(
                os.environ.get("NEWSCRAWLER_CONFIG", AppPaths.default().config_dir / "config.toml")
            )
        )
        .expanduser()
        .resolve()
    )


def initialize(config: Path, args: argparse.Namespace) -> Record:
    config.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    resources = files("newscrawler_local").joinpath("defaults")
    if not config.exists():
        text = (
            resources.joinpath("config.example.toml")
            .read_text(encoding="utf-8")
            .replace('file = "profile.example.txt"', 'file = "profile.txt"')
        )
        if args.strata_env_file:
            value = json.dumps(str(Path(args.strata_env_file).expanduser().resolve()))
            name = json.dumps(args.strata_key_name)
            text = text.replace(
                "[inference]",
                "[inference]\napi_key_file = " + value + "\napi_key_file_variable = " + name,
            )
        if args.data_dir:
            text = text.replace(
                '# data_dir = "./data"',
                "data_dir = " + json.dumps(str(Path(args.data_dir).expanduser().resolve())),
            )
        if args.profile_file:
            text = text.replace(
                'file = "profile.txt"',
                "file = " + json.dumps(str(Path(args.profile_file).expanduser().resolve())),
            )
        if args.strata_url:
            text = text.replace(
                'base_url = "http://127.0.0.1:8080/v1"', "base_url = " + json.dumps(args.strata_url)
            )
        if args.model:
            text = text.replace(
                'model = "qwen3.8-flash-next-iq3_s"', "model = " + json.dumps(args.model)
            )
        # Never overwrite existing configuration, even if another initializer races.
        with config.open("x", encoding="utf-8") as handle:
            handle.write(text)
        config.chmod(0o600)
    settings = configured(args, config)
    profile = settings.profile_path(config)
    if not profile.exists():
        profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with profile.open("x", encoding="utf-8") as handle:
            handle.write(resources.joinpath("profile.example.txt").read_text(encoding="utf-8"))
        profile.chmod(0o600)
    templates = config.parent / "source_templates"
    templates.mkdir(parents=True, exist_ok=True, mode=0o700)
    for resource in resources.joinpath("source_templates").iterdir():
        target = templates / resource.name
        if resource.is_file() and not target.exists():
            with target.open("x", encoding="utf-8") as handle:
                handle.write(resource.read_text(encoding="utf-8"))
            target.chmod(0o600)
    settings.resolve(settings.plugins.directory, config).mkdir(
        parents=True, exist_ok=True, mode=0o700
    )
    data = settings.data_path(config)
    with exclusive(data):
        Repository.initialize(data / "newscrawler.sqlite3")
        with Repository(data / "newscrawler.sqlite3") as repo:
            repo.register_sources(settings.sources)
    return {
        "status": "succeeded",
        "config_file": str(config),
        "profile_file": str(profile),
        "data_dir": str(data),
        "source_templates": str(templates),
    }


def configured(args: argparse.Namespace, config: Path) -> Settings:
    overrides = {
        key: value
        for key, value in {
            "storage.data_dir": args.data_dir,
            "profile.file": args.profile_file,
            "inference.base_url": args.strata_url,
            "inference.model": args.model,
        }.items()
        if value is not None
    }
    return load_settings(config, overrides)


def dispatch(args: argparse.Namespace, config: Path) -> tuple[Record, int]:
    if args.command == "init":
        return initialize(config, args), 0
    if args.command == "restore":
        return restore(args.source.resolve(), args.output.resolve()), 0
    if args.command == "paths":
        defaults = AppPaths.default().as_dict()
        if config.exists():
            settings = configured(args, config)
            defaults.update(
                {
                    "data_dir": str(settings.data_path(config)),
                    "output_dir": str(settings.output_path(config)),
                }
            )
        return {"status": "succeeded", "config_file": str(config), "paths": defaults}, 0
    settings = configured(args, config)
    if args.command == "config":
        return {
            "status": "succeeded",
            "config_file": str(config),
            "config_version": settings.config_version,
            "mode": settings.mode,
            "profile_file": str(settings.profile_path(config)),
            "scope": "schema_only",
        }, 0
    if args.command == "doctor":
        return doctor(settings, config, inference=args.inference)
    if args.command in {"run", "resume"}:
        if args.command == "run":
            if args.request_id and (
                len(args.request_id) > 200 or any(c in args.request_id for c in "\r\n\0")
            ):
                raise AppError("Invalid job ID.", category="configuration", code=2)
            result = run_pipeline(
                settings,
                config,
                source_ids=args.source_ids,
                request_id=args.request_id,
                delivery=args.delivery,
            )
        else:
            result = run_pipeline(
                settings, config, resume_id=args.run_id, fetch_sources=False, delivery=args.delivery
            )
        return result.public(), result.code
    if args.command == "serve":
        service(settings, config)
        return {"status": "stopped"}, 0
    data = settings.data_path(config)
    readonly = args.command in {"status", "results", "sources"} and not (
        args.command == "results" and args.output
    )
    readonly = readonly or (args.command == "deliveries" and args.delivery_command == "list")
    readonly = readonly or args.command == "diagnose"
    if readonly:
        try:
            Repository.upgrade_if_needed(data / "newscrawler.sqlite3")
        except sqlite3.OperationalError:
            pass
        with Repository(data / "newscrawler.sqlite3", readonly=True) as repo:
            if args.command == "status":
                if args.run_id:
                    run = repo.one("SELECT * FROM runs WHERE id=?", (args.run_id,))
                    if not run:
                        raise AppError("Run not found.", category="results")
                    run["result"] = json.loads(run.pop("result_json"))
                    return {"status": "succeeded", "run": run}, 0
                return {"status": "succeeded", **repo.status()}, 0
            if args.command == "sources":
                rows = {
                    r["id"]: r for r in repo.rows("SELECT id,last_success,last_error FROM sources")
                }
                return {
                    "status": "succeeded",
                    "sources": [{**s.model_dump(), **rows.get(s.id, {})} for s in settings.sources],
                }, 0
            if args.command == "deliveries":
                return {
                    "status": "succeeded",
                    "deliveries": repo.rows(
                        "SELECT id,newsletter_id,recipient,status,attempts,error,upda"
                        "ted_at FROM deliveries ORDER BY rowid DESC"
                    ),
                }, 0
            if args.command == "diagnose":
                if args.diagnose_command == "article":
                    disposition = repo.article_disposition(args.reference)
                    if not disposition:
                        raise AppError("Article not found.", category="results", code=1)
                    return {"status": "succeeded", **disposition}, 0
                run_id = args.run_id or (
                    repo.one("SELECT id FROM runs ORDER BY started_at DESC LIMIT 1") or {}
                ).get("id")
                if not run_id or not repo.one("SELECT id FROM runs WHERE id=?", (run_id,)):
                    raise AppError("Run not found.", category="results", code=1)
                counts = repo.trace_counts(run_id)
                rows = repo.trace_rows(run_id)
                payload = {
                    "status": "succeeded",
                    "run_id": run_id,
                    "terminal_counts": counts,
                    "fetched_total": sum(counts.values()),
                    "trace": [dict(r) for r in rows],
                }
                if args.output:
                    if args.format == "csv":
                        import csv

                        with args.output.open("w", encoding="utf-8", newline="") as handle:
                            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["run_id"])
                            writer.writeheader()
                            writer.writerows(dict(r) for r in rows)
                    else:
                        args.output.write_text(
                            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
                        )
                    return {"status": "succeeded", "run_id": run_id, "output": str(args.output)}, 0
                if args.format == "csv":
                    import csv
                    import sys

                    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()) if rows else ["run_id"])
                    writer.writeheader()
                    writer.writerows(dict(r) for r in rows)
                    return {}, 0
                return payload, 0
            newsletter = repo.newsletter(args.id)
            if not newsletter:
                raise AppError("No completed newsletter is available.", category="results", code=1)
            snapshot = json.loads(newsletter["snapshot_json"])
            if args.as_json:
                return {
                    "status": "succeeded",
                    "newsletter": snapshot,
                    "files": json.loads(newsletter["paths_json"]),
                }, 0
            if args.format == "markdown":
                print(markdown(snapshot))
            elif args.format == "json":
                print(json.dumps(snapshot, ensure_ascii=False, indent=2))
            else:
                from newscrawler_local.delivery.renderer import html

                print(html(snapshot))
            return {}, 0
    with exclusive(data), Repository(data / "newscrawler.sqlite3") as repo:
        repo.recover()
        if args.command == "backup":
            return backup(repo, settings, config, args.output.resolve()), 0
        if args.command == "cleanup":
            return cleanup(repo, settings, config, dry_run=args.dry_run), 0
        if args.command == "migrate-legacy":
            return import_legacy(
                repo, args.source.resolve(), dry_run=args.dry_run, jsonl=args.jsonl
            ), 0
        if args.command == "results":
            newsletter = repo.newsletter(args.id)
            if not newsletter:
                raise AppError("No newsletter is available.", category="results")
            paths = render(
                json.loads(newsletter["snapshot_json"]), args.output.resolve(), [args.format]
            )
            return {"status": "succeeded", "files": paths}, 0
        if args.command == "deliveries":
            if not settings.smtp.enabled:
                raise AppError("SMTP is disabled.", category="configuration", code=2)
            if args.delivery_command == "retry":
                delivery = repo.one("SELECT * FROM deliveries WHERE id=?", (args.id,))
                if not delivery or delivery["status"] not in {"failed", "unknown"}:
                    raise AppError(
                        "Request redelivery only for failed or unclear deliveries.",
                        category="configuration",
                        code=2,
                    )
                if delivery["status"] == "unknown" and not args.accept_duplicate_risk:
                    raise AppError(
                        "Check unclear SMTP acceptance first; then use --accept-duplicate-risk.",
                        category="configuration",
                        code=2,
                    )
                repo.delivery_state(args.id, "pending")
            errors, exports = flush(
                repo,
                settings.output_path(config),
                list(settings.output.formats),
                Deadline(settings.runtime.run_timeout_seconds),
                smtp=True,
                delivery_id=args.id if args.delivery_command == "retry" else None,
            )
            return {
                "status": "failed" if errors else "succeeded",
                "errors": errors,
                "exported": exports,
            }, 2 if any(e.get("code") == 2 for e in errors) else 40 if errors else 0
    raise AppError("Unknown operation.", category="configuration", code=2)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stderr,
    )
    # HTTPX info logs include request URLs; keep network adapter internals out of normal logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        config = configuration_path(args)
        payload, code = dispatch(args, config)
        if payload:
            emit(payload, as_json=args.as_json)
        return code
    except (AppError, ConfigurationError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        code = (
            exc.code
            if isinstance(exc, AppError)
            else 2
            if isinstance(exc, (ConfigurationError, ValueError, RuntimeError))
            else 1
        )
        category = (
            exc.category
            if isinstance(exc, AppError)
            else "configuration"
            if code == 2
            else "runtime"
        )
        message = (
            str(exc)
            if isinstance(exc, (AppError, ConfigurationError))
            else "Operation failed; check paths, permissions and configuration."
        )
        payload = {"status": "failed", "errors": [{"category": category, "message": message}]}
        if code == 20:
            try:
                current_settings = configured(args, configuration_path(args))
                with Repository(
                    current_settings.data_path(configuration_path(args)) / "newscrawler.sqlite3",
                    readonly=True,
                ) as repo:
                    running = repo.one(
                        "SELECT id FROM runs WHERE status='running' ORDER BY rowid DESC LIMIT 1"
                    )
                    payload["run_id"] = running["id"] if running else None
            except (AppError, ConfigurationError, OSError, ValueError, RuntimeError, sqlite3.Error):
                pass
        emit(payload, as_json=args.as_json)
        print(message, file=sys.stderr)
        return code
    except Exception:
        if args.verbose:
            logging.exception("Unexpected application error")
        emit(
            {
                "status": "failed",
                "errors": [
                    {
                        "category": "runtime",
                        "message": "Unexpected program error; check run state and diagnostics.",
                    }
                ],
            },
            as_json=args.as_json,
        )
        return 1
    except KeyboardInterrupt:
        emit(
            {
                "status": "interrupted",
                "errors": [
                    {
                        "category": "interrupted",
                        "message": "Processing interrupted; open work is preserved.",
                    }
                ],
            },
            as_json=args.as_json,
        )
        return 1
