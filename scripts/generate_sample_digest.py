"""Regenerate the committed example digest from synthetic article fixtures.

Offline and deterministic: the newsletter ID is derived from the fixture bytes,
so a repeated run reproduces the committed files byte for byte. No inference,
no network access and no delivery are involved.
"""

import argparse
import hashlib
import json
from pathlib import Path

from newscrawler_local.delivery.renderer import render

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = ROOT / "examples" / "sample_digest" / "articles.sample.json"
DEFAULT_OUTPUT = ROOT / "examples" / "sample_digest"


def build_snapshot(fixture_bytes: bytes) -> dict:
    fixture = json.loads(fixture_bytes.decode("utf-8"))
    for item in fixture["items"]:
        for key in ("title", "content", "url", "lang", "source_name"):
            if not isinstance(item.get(key), str) or not item[key]:
                raise SystemExit(f"Fixture item is missing a usable {key!r} string.")
    newsletter_id = "newsletter-" + hashlib.sha256(fixture_bytes).hexdigest()[:32]
    return {
        "schema_version": "1.0",
        "id": newsletter_id,
        "created_at": fixture["created_at"],
        "profile_hash": fixture["profile_hash"],
        "items": fixture["items"],
        "diagnostics": fixture.get("diagnostics", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--formats",
        nargs="+",
        choices=["html", "markdown", "json"],
        default=["html", "markdown", "json"],
    )
    args = parser.parse_args()
    fixture_bytes = args.fixture.read_bytes()
    snapshot = build_snapshot(fixture_bytes)
    paths = render(snapshot, args.output_dir.resolve(), args.formats)
    print(json.dumps({"id": snapshot["id"], "files": paths}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
