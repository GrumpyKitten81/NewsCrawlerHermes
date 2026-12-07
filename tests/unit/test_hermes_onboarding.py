"""Onboarding preflight and named wrapper rendering (offline)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _fake_checkout(tmp_path: Path) -> Path:
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    (checkout / "profile.txt").write_text("Interessen: Technik\n", encoding="utf-8")
    (checkout / "config.toml").write_text(
        (
            'config_version = 1\nmode = "external"\n\n[[sources]]\nid = '
            '"example"\nname = "Example"\nurl = '
            '"https://example.org/feed.xml"\nkind = "rss"\nenabled = '
            "true\n\n[inference]\nbase_url = "
            '"http://127.0.0.1:9/v1"\n\n[smtp]\nenabled = false\n'
        ),
        encoding="utf-8",
    )
    return checkout


def _fake_hermes_home(tmp_path: Path, with_job: bool) -> Path:
    home = tmp_path / "hermes"
    (home / "cron").mkdir(parents=True)
    jobs = (
        [
            {
                "id": "abc123",
                "name": "Local NewsCrawler",
                "script": "newscrawler_job.py",
                "schedule": {"kind": "cron", "expr": "0 9,12,18 * * *"},
                "enabled": True,
                "deliver": "local",
            }
        ]
        if with_job
        else []
    )
    (home / "cron" / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    (home / "scripts").mkdir()
    (home / "skills").mkdir()
    return home


def test_onboarding_check_reports_state_and_next_steps(tmp_path: Path) -> None:
    checkout = _fake_checkout(tmp_path)
    home = _fake_hermes_home(tmp_path, with_job=False)
    out = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "hermes_onboarding_check.py"),
            "--checkout",
            str(checkout),
            "--hermes-home",
            str(home),
        ],
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    report = json.loads(out.stdout)
    state = report["state"]
    assert state["checkout_is_repo"] is True
    assert state["config_present"] is True
    assert state["sources_enabled"] == 1
    assert state["profile_present"] is True
    assert state["smtp_enabled"] is False
    assert state["inference_reachable"] is False
    assert state["skill_installed"] is False
    assert state["cron_jobs_matching"] == []
    assert any(step.startswith("cron (only upon") for step in report["next_steps"])
    assert "secret" not in out.stdout.lower()


def test_onboarding_check_detects_existing_cron_job(tmp_path: Path) -> None:
    checkout = _fake_checkout(tmp_path)
    home = _fake_hermes_home(tmp_path, with_job=True)
    (home / "scripts" / "newscrawler_job.py").write_text("# wrapper\n", encoding="utf-8")
    skill_dir = home / "skills" / "newscrawler-local"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("# skill\n", encoding="utf-8")
    out = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "hermes_onboarding_check.py"),
            "--checkout",
            str(checkout),
            "--hermes-home",
            str(home),
        ],
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    report = json.loads(out.stdout)
    assert [job["id"] for job in report["state"]["cron_jobs_matching"]] == ["abc123"]
    assert any(step.startswith("cron: already configured") for step in report["next_steps"])


def test_render_hermes_named_wrapper_is_never_overwritten(tmp_path: Path) -> None:
    checkout = tmp_path / "app"
    checkout.mkdir()
    out_dir = tmp_path / "scripts"
    common = [
        sys.executable,
        str(ROOT / "scripts" / "render_hermes.py"),
        "--app",
        str(checkout),
        "--config",
        str(checkout / "config.toml"),
        "--output",
        str(out_dir),
    ]
    subprocess.run([*common, "--name", "e2e_job.py"], check=True, capture_output=True, timeout=60)
    produced = out_dir / "e2e_job.py"
    assert produced.is_file() and "--app" in produced.read_text(encoding="utf-8")
    retry = subprocess.run(
        [*common, "--name", "e2e_job.py"], capture_output=True, encoding="utf-8", timeout=60
    )
    assert retry.returncode != 0
    reject = subprocess.run(
        [*common, "--name", "sub/../evil.py"], capture_output=True, encoding="utf-8", timeout=60
    )
    assert reject.returncode != 0


def test_preflight_json_is_utf8_with_legacy_pipe_encoding(tmp_path):
    root = tmp_path / "reader-漢"
    root.mkdir()
    checkout = _fake_checkout(root)
    binary = (
        checkout
        / ".venv"
        / ("Scripts" if os.name == "nt" else "bin")
        / ("newscrawler-local.exe" if os.name == "nt" else "newscrawler-local")
    )
    binary.parent.mkdir(parents=True)
    binary.touch()
    home = _fake_hermes_home(root, with_job=True)
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "hermes_onboarding_check.py"),
            "--checkout",
            str(checkout),
            "--hermes-home",
            str(home),
        ],
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
        check=True,
        timeout=30,
    )
    report = json.loads(result.stdout.decode("utf-8"))
    assert report["checkout"] == str(checkout.resolve())
    assert report["state"]["app_installed"] is True
    assert not any(step.startswith("install:") for step in report["next_steps"])
    assert any("already configured —" in step for step in report["next_steps"])
