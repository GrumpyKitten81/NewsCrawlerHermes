"""The committed example digest must stay reproducible and private-free."""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "examples" / "sample_digest"
FIXTURE = SAMPLE_DIR / "articles.sample.json"


def _committed_digest_dir() -> Path:
    candidates = list(SAMPLE_DIR.glob("newsletter-*"))
    assert len(candidates) == 1, "exactly one committed sample digest is expected"
    return candidates[0]


def test_regenerated_sample_matches_committed_digest(tmp_path: Path) -> None:
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "generate_sample_digest.py"),
            "--output-dir",
            str(tmp_path),
        ],
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=120,
    )
    produced = tmp_path / _committed_digest_dir().name
    for name in ("digest.html", "digest.md", "digest.json"):
        assert (produced / name).read_bytes() == (_committed_digest_dir() / name).read_bytes(), (
            f"{name} drifted; rerun scripts/generate_sample_digest.py and commit the result"
        )


def test_sample_fixture_is_synthetic_only() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for item in fixture["items"]:
        assert item["url"].startswith("https://sample.example.org/")
        assert "synthetic" in item["source_name"].lower()
        assert item["lang"] == "en"


def test_default_example_config_keeps_sources_empty() -> None:
    config = tomllib.loads((ROOT / "config.example.toml").read_text(encoding="utf-8"))
    assert config["sources"] == []
    assert config["smtp"]["enabled"] is False


def test_optin_config_uses_public_https_feeds() -> None:
    config = tomllib.loads((ROOT / "examples" / "sources.optin.toml").read_text(encoding="utf-8"))
    sources = config["sources"]
    assert sources, "the opt-in sample must carry at least one example feed"
    for source in sources:
        assert source["url"].startswith("https://")
        assert source["kind"] == "rss"
        assert source["enabled"] is True
    assert config["smtp"]["enabled"] is False
    assert all(source["id"].startswith("example_") for source in sources)
