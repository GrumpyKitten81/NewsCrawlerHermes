"""Explicit, paid OpenRouter smoke test using only synthetic data and temporary storage."""

import argparse
import json
import tempfile
from pathlib import Path

import httpx

from newscrawler_local.models import AppError
from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository
from newscrawler_local.settings import Settings

FEED = b"""<rss version="2.0"><channel><title>Synthetic</title><item>
<title>Robotics toolkit adds reproducible simulation benchmarks</title>
<link>https://example.test/robotics-toolkit</link>
<description>A fictional open source robotics toolkit adds reproducible simulation
benchmarks and documents how developers can compare navigation algorithms.</description>
</item></channel></rss>"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-cloud", action="store_true", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--key-file")
    parser.add_argument("--key-variable", default="OPENROUTER_API_KEY")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="newscrawler-openrouter-") as temporary:
        work = Path(temporary)
        config = work / "config.toml"
        (work / "profile.txt").write_text(
            "Synthetic test reader interested in open source robotics and simulation benchmarks.",
            encoding="utf-8",
        )
        settings = Settings.model_validate(
            {
                "storage": {"data_dir": str(work / "data")},
                "output": {"formats": ["json"]},
                "inference": {
                    "provider": "openrouter",
                    "allow_cloud": True,
                    "base_url": "https://openrouter.ai/api/v1",
                    "model": args.model,
                    "api_key_file": args.key_file,
                    "api_key_file_variable": args.key_variable if args.key_file else None,
                    "output_mode": "json_schema",
                    "max_output_tokens": 256,
                    "max_retries": 0,
                },
                "sources": [
                    {
                        "id": "synthetic",
                        "name": "Synthetic smoke fixture",
                        "url": "https://example.test/feed.xml",
                    }
                ],
            }
        )
        Repository.initialize(work / "data" / "newscrawler.sqlite3")
        with httpx.HTTPTransport() as network:

            def dispatch(request: httpx.Request) -> httpx.Response:
                if request.url.host == "example.test":
                    return httpx.Response(200, content=FEED)
                if request.url.host == "openrouter.ai":
                    return network.handle_request(request)
                raise AssertionError("Unexpected smoke-test destination")

            result = run_pipeline(
                settings, config, delivery="none", transport=httpx.MockTransport(dispatch)
            )
        print(
            json.dumps(
                {
                    "status": result.status,
                    "code": result.code,
                    "model": args.model,
                    "counts": result.counts.model_dump(),
                    "errors": result.errors,
                    "synthetic_only": True,
                },
                ensure_ascii=True,
            )
        )
        return result.code if result.code else (0 if result.counts.selected == 1 else 1)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AppError as error:
        print(json.dumps({"status": "failed", "category": error.category, "code": error.code}))
        raise SystemExit(error.code) from None
