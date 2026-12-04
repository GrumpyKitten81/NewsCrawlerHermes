"""Small, side-effect-free bootstrap CLI; stdout JSON is reserved for data."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from newscrawler_local import __version__
from newscrawler_local.paths import AppPaths
from newscrawler_local.settings import ConfigurationError, load_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="newscrawler-local",
        description="Lokaler NewsCrawler: Projektgrundgerüst, Verarbeitung noch ausstehend.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--config", type=Path, help="Explizite TOML-Konfigurationsdatei")
    commands = parser.add_subparsers(dest="command", required=True)
    paths = commands.add_parser("paths", help="Standardverzeichnisse anzeigen, ohne sie anzulegen")
    paths.add_argument("--json", action="store_true", dest="as_json")
    config = commands.add_parser("config", help="Konfiguration lokal prüfen")
    checks = config.add_subparsers(dest="config_command", required=True)
    check = checks.add_parser("check", help="TOML und Schema prüfen, ohne Netzwerkzugriff")
    check.add_argument("--json", action="store_true", dest="as_json")
    return parser


def emit(payload: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"schema_version": "1.0", **payload}, ensure_ascii=False))
    else:
        for key, value in payload.items():
            print(f"{key}: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "paths":
        emit({"status": "succeeded", "paths": AppPaths.default().as_dict()}, as_json=args.as_json)
        return 0
    if args.config is None:
        message = "Für config check ist --config <datei> erforderlich."
        if args.as_json:
            emit(
                {"status": "failed", "errors": [{"category": "configuration", "message": message}]},
                as_json=True,
            )
        print(message, file=sys.stderr)
        return 2
    try:
        config_path = args.config.expanduser().resolve()
        settings = load_settings(config_path)
        profile_path = settings.profile_path(config_path)
    except (ValueError, OSError, RuntimeError) as exc:
        message = (
            str(exc) if isinstance(exc, ConfigurationError) else "Ungültiger Konfigurationspfad."
        )
        if args.as_json:
            emit(
                {"status": "failed", "errors": [{"category": "configuration", "message": message}]},
                as_json=True,
            )
        print(message, file=sys.stderr)
        return 2
    emit(
        {
            "status": "succeeded",
            "config_file": str(config_path),
            "config_version": settings.config_version,
            "mode": settings.mode,
            "profile_file": str(profile_path),
            "scope": "schema_only",
        },
        as_json=args.as_json,
    )
    return 0
