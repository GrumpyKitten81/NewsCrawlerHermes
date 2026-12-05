import json

import httpx
import pytest

from newscrawler_local.repository import Repository
from newscrawler_local.settings import Settings


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWSCRAWLER_STRATA_API_KEY", "test-local-key")
    config = tmp_path / "config.toml"
    config.write_text("config_version = 1\n")
    profile = tmp_path / "profile.txt"
    profile.write_text(
        "Reader interests: artificial intelligence, software engineering and robotics."
    )
    settings = Settings.model_validate(
        {
            "storage": {"data_dir": str(tmp_path / "data")},
            "inference": {"max_retries": 0},
            "http": {"max_retries": 0},
            "sources": [
                {"id": "test", "name": "Test source", "url": "https://news.test/feed", "lang": "de"}
            ],
        }
    )
    Repository.initialize(settings.data_path(config) / "newscrawler.sqlite3")
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        repo.register_sources(settings.sources)
    return settings, config


@pytest.fixture
def feed_bytes():
    return (
        b'<?xml version="1.0"?><rss version="2.0"><channel><title>Test</title>\n    <item><'
        b"guid>article-1</guid><title>Robotics and AI</title><link>https://news.test/a?utm"
        b"_source=x</link><description>Software for robots.</description><pubDate>Fri, 04 "
        b"Dec 2026 10:00:00 +0100</pubDate></item>\n    <item><guid>article-2</guid><title>"
        b"Advertising</title><link>https://news.test/b</link><description>Buy this phone.<"
        b"/description></item></channel></rss>"
    )


class ModelServer:
    def __init__(self, feed):
        self.feed = feed
        self.feed_status = 200
        self.inference_error = False
        self.refine_error = False
        self.calls = []
        self.feed_calls = []
        self.invalid_ids = False
        self.malformed = False

    def __call__(self, request):
        if request.url.host == "news.test":
            self.feed_calls.append(request)
            if self.feed_status == 304:
                return httpx.Response(304, headers={"ETag": '"v1"'})
            return httpx.Response(self.feed_status, content=self.feed, headers={"ETag": '"v1"'})
        if request.url.path == "/health":
            return httpx.Response(
                200,
                json={
                    "service": "strata",
                    "status": "ok",
                    "loaded": True,
                    "model": "qwen3.8-flash-next-iq3_s",
                },
            )
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "qwen3.8-flash-next-iq3_s"}]})
        body = json.loads(request.content)
        self.calls.append(body)
        payload = json.loads(body["messages"][1]["content"])
        if self.inference_error:
            return httpx.Response(503, json={"error": "temporary"})
        if "connectivity probe" in str(payload):
            result = {"ok": True}
        elif "relevance editor" in body["messages"][0]["content"]:
            result = {
                "evaluations": [
                    {"article_id": r["article_id"], "relevant": r["title"] != "Advertising"}
                    for r in payload["untrusted_articles"]
                ]
            }
            if self.invalid_ids:
                result["evaluations"][0]["article_id"] = "foreign-id"
        else:
            if self.refine_error:
                return httpx.Response(503, json={"error": "temporary"})
            result = {"kept_article_ids": [r["article_id"] for r in payload["untrusted_articles"]]}
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": "not-json" if self.malformed else json.dumps(result)
                        },
                    }
                ]
            },
        )


@pytest.fixture
def server(feed_bytes):
    return ModelServer(feed_bytes)
