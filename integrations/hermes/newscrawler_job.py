#!/usr/bin/env python3
"""Standalone standard-library Hermes script; never evaluates or rewrites articles."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


def execute(
    app: Path, config: Path, timeout: int, grace: int, request_id: str | None = None
) -> tuple[int, dict]:
    command = [str(app), "--config", str(config), "run", "--once", "--json"]
    if request_id:
        command += ["--request-id", request_id]
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        child = subprocess.Popen(
            command, stdout=stdout, stderr=stderr, start_new_session=os.name != "nt"
        )
        try:
            child.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if child.poll() is None:
                if os.name == "nt":
                    child.terminate()
                else:
                    os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=grace)
                except subprocess.TimeoutExpired:
                    if os.name == "nt":
                        child.kill()
                    else:
                        os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=10)
            return 1, {"status": "failed", "errors": [{"category": "wrapper_timeout"}]}
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
        stdout.seek(0)
        raw = stdout.read(2_000_001)
        try:
            if len(raw) > 2_000_000:
                raise ValueError("output too large")
            payload = json.loads(raw)
            if payload.get("schema_version") != "1.0" or payload.get("status") not in {
                "succeeded",
                "partial",
                "failed",
                "interrupted",
                "skipped",
            }:
                raise ValueError("invalid contract")
            expected = {
                0: {"succeeded"},
                10: {"partial"},
                20: {"skipped", "failed"},
                2: {"failed", "partial"},
                30: {"partial", "failed"},
                40: {"partial", "failed"},
                1: {"failed", "interrupted"},
            }
            if payload["status"] not in expected.get(child.returncode, set()):
                raise ValueError("exit/status mismatch")
        except (ValueError, TypeError, AttributeError):
            return 1, {"status": "failed", "errors": [{"category": "wrapper_contract"}]}
        return child.returncode, payload


def report(code: int, payload: dict) -> int:
    if code == 20:
        return 0
    newsletter = payload.get("newsletter")
    if code == 0 and not newsletter:
        return 0
    run_id = payload.get("run_id", "unknown")
    if code != 0:
        categories = ",".join(
            sorted({str(e.get("category", "runtime")) for e in payload.get("errors", [])})
        )
        print(f"NewsCrawler: status={payload.get('status')} run={run_id} errors={categories}")
    elif newsletter:
        files = newsletter.get("files", {})
        print(f"NewsCrawler: {newsletter['id']}\n{files.get('markdown', files.get('html', ''))}")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1860)
    parser.add_argument("--grace", type=int, default=15)
    parser.add_argument("--request-id")
    args = parser.parse_args(argv)
    if (
        not args.app.is_absolute()
        or not args.config.is_absolute()
        or args.timeout <= 0
        or args.grace <= 0
    ):
        parser.error("Absolute application/config paths and positive timeouts required")
    try:
        code, payload = execute(args.app, args.config, args.timeout, args.grace, args.request_id)
        return report(code, payload)
    except (OSError, ValueError):
        print("NewsCrawler: wrapper startup failed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
