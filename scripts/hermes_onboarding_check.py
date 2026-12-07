"""Read-only Hermes onboarding preflight: report state and next steps as JSON.

Stdlib only. Never writes, never prints secrets, never activates anything.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import tomllib
import urllib.parse
from pathlib import Path


def _read_config(checkout: Path) -> dict | None:
    config_path = checkout / "config.toml"
    if not config_path.is_file():
        return None
    try:
        return tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _inference_reachable(base_url: str) -> bool:
    parsed = urllib.parse.urlsplit(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


def _cron_matches(hermes_home: Path, script_name: str, name_pattern: str) -> list[dict]:
    jobs_file = hermes_home / "cron" / "jobs.json"
    if not jobs_file.is_file():
        return []
    try:
        data = json.loads(jobs_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    jobs = data if isinstance(data, list) else data.get("jobs", [])
    pattern = re.compile(name_pattern, re.IGNORECASE)
    matches = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if job.get("script") == script_name or pattern.search(str(job.get("name", ""))):
            matches.append(
                {
                    "id": job.get("id"),
                    "name": job.get("name"),
                    "script": job.get("script"),
                    "schedule": (job.get("schedule") or {}).get("display")
                    or (job.get("schedule") or {}).get("expr"),
                    "enabled": job.get("enabled", True),
                    "deliver": job.get("deliver"),
                }
            )
    return matches


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--hermes-home", type=Path, default=Path.home() / ".hermes")
    parser.add_argument("--script-name", default="newscrawler_job.py")
    parser.add_argument("--name-pattern", default="newscrawler|news[- ]?crawler")
    parser.add_argument(
        "--json", action="store_true", help="output is always JSON; flag for CLI parity"
    )
    args = parser.parse_args()

    checkout = args.checkout.resolve()
    app_binary = (
        checkout
        / ".venv"
        / ("Scripts" if os.name == "nt" else "bin")
        / ("newscrawler-local.exe" if os.name == "nt" else "newscrawler-local")
    )
    hermes_home = args.hermes_home.expanduser().resolve()
    config = _read_config(checkout)
    config_present = bool(config)

    sources = (config or {}).get("sources", [])
    enabled_sources = [s for s in sources if isinstance(s, dict) and s.get("enabled")]
    inference = (config or {}).get("inference", {}) if config else {}
    profile_file = ((config or {}).get("profile") or {}).get("file", "profile.txt")

    profile_path = checkout / profile_file

    skill_installed = (hermes_home / "skills" / "newscrawler-local" / "SKILL.md").is_file()

    state = {
        "checkout_is_repo": (checkout / "pyproject.toml").is_file(),
        "uv_available": _which("uv"),
        "app_installed": app_binary.is_file(),
        "config_present": config_present,
        "sources_enabled": len(enabled_sources),
        "profile_present": profile_path.is_file(),
        "inference_configured": bool(inference.get("base_url")),
        "inference_reachable": _inference_reachable(str(inference.get("base_url", "")))
        if inference.get("base_url")
        else False,
        "smtp_enabled": bool(((config or {}).get("smtp") or {}).get("enabled")),
        "skill_installed": skill_installed,
        "wrapper_script_present": (hermes_home / "scripts" / args.script_name).is_file(),
        "cron_jobs_matching": _cron_matches(hermes_home, args.script_name, args.name_pattern),
    }

    steps: list[str] = []
    if not state["checkout_is_repo"]:
        steps.append("checkout: no NewsCrawlerHermes checkout (pyproject.toml missing)")
    if not state["uv_available"]:
        steps.append("install: uv installieren (https://docs.astral.sh/uv/) — Betreiber fragen")
    if not state["app_installed"]:
        steps.append(f"install: cd {checkout} && uv sync --locked --dev")
    if not state["config_present"]:
        steps.append(
            f"init: cd {checkout} && uv run --locked newscrawler-local --config ./config.toml"
            " --data-dir ./data init --json"
            " --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY"
        )
    if config_present and state["sources_enabled"] == 0:
        steps.append(
            "configure: clarify sources with the operator; template "
            "examples/sources.optin.toml is opt-in (add entries "
            "according to the operator's rules in ./config.toml)"
        )
    if config_present and not state["inference_reachable"]:
        steps.append(
            "inference: start local Strata or correct "
            "base_url/model in ./config.toml; then: uv run --locked "
            "newscrawler-local --config ./config.toml doctor "
            "--inference --json"
        )
    if not state["skill_installed"]:
        steps.append(
            "skill: copy integrations/hermes/newscrawler-local/SKILL.md to "
            f"{hermes_home / 'skills' / 'newscrawler-local' / 'SKILL.md'} "
            "(do not overwrite)"
        )
    if not state["wrapper_script_present"]:
        steps.append(
            f"wrapper: uv run --locked python scripts/render_hermes.py --app"
            f" {app_binary}"
            f" --config {checkout / 'config.toml'} --output {hermes_home / 'scripts'}"
            f" --name {args.script_name}"
        )
    if not state["cron_jobs_matching"]:
        steps.append(
            "cron (only upon explicit request and successful test run): "
            'hermes cron create "<times>" --name "<name>" --timezone <tz> '
            f"--script {args.script_name} --no-agent --deliver local --catch-up on"
        )
    else:
        steps.append("cron: already configured — do not create a duplicate job (idempotency)")

    print(
        json.dumps(
            {
                "schema_version": "1.0",
                "checkout": str(checkout),
                "hermes_home": str(hermes_home),
                "state": state,
                "next_steps": steps,
                "onboarding_complete": not [s for s in steps if not s.startswith("cron: bereits")],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _which(name: str) -> bool:
    import shutil

    return shutil.which(name) is not None


if __name__ == "__main__":
    main()
