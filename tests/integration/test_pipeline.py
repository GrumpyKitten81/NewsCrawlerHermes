import json
from pathlib import Path

import httpx
import pytest

from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository

pytestmark = pytest.mark.integration


def test_full_run_repeat_and_stable_request_id(app, server):
    settings, config = app
    transport = httpx.MockTransport(server)
    result = run_pipeline(settings, config, transport=transport, request_id="first")
    assert result.code == 0 and result.status == "succeeded"
    assert result.counts.fetched == 2 and result.counts.evaluated == 2
    assert result.counts.relevant == 1 and result.counts.selected == 1
    assert set(result.newsletter["files"]) == {"html", "markdown", "json"}
    snapshot = json.loads(Path(result.newsletter["files"]["json"]).read_text())
    assert snapshot["items"][0]["url"] == "https://news.test/a"
    assert len(server.calls) == 2
    duplicate = run_pipeline(settings, config, transport=transport, request_id="first")
    assert duplicate.code == 20 and duplicate.run_id == result.run_id
    second = run_pipeline(settings, config, transport=transport)
    assert second.code == 0 and second.counts.evaluated == 0 and second.newsletter is None
    assert len(server.calls) == 2
    assert server.feed_calls[-1].headers["If-None-Match"] == '"v1"'


def test_pending_evaluation_resumes_after_304_without_new_articles(app, server):
    settings, config = app
    server.inference_error = True
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == 30 and first.counts.new == 2 and first.newsletter is None
    server.inference_error = False
    server.feed_status = 304
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.code == 0 and second.counts.fetched == 0 and second.counts.evaluated == 2
    assert second.newsletter["render_status"] == "rendered"


def test_refiner_failure_never_publishes_all_and_is_retryable(app, server):
    settings, config = app
    server.refine_error = True
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == 30 and first.counts.evaluated == 2 and first.newsletter is None
    server.refine_error = False
    server.feed_status = 304
    second = run_pipeline(
        settings,
        config,
        transport=httpx.MockTransport(server),
        resume_id=first.run_id,
        fetch_sources=False,
    )
    assert second.code == 0 and second.counts.evaluated == 0 and second.counts.selected == 1
    assert len(server.feed_calls) == 1


def test_invalid_ids_stay_errors_instead_of_editorial_rejections(app, server):
    settings, config = app
    server.invalid_ids = True
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 30 and result.counts.evaluated == 0 and result.newsletter is None
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        assert {r["status"] for r in repo.rows("SELECT status FROM evaluations")} == {"error"}
    assert len(server.calls) == 2


def test_missing_key_still_preserves_fetched_articles(app, server, monkeypatch):
    settings, config = app
    monkeypatch.delenv("NEWSCRAWLER_STRATA_API_KEY")
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 2 and result.counts.new == 2
    assert "test-local-key" not in result.model_dump_json()
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        assert repo.one("SELECT count(*) AS n FROM articles")["n"] == 2


def test_export_failure_is_recovered_without_repeat_inference(app, server, monkeypatch):
    settings, config = app
    from newscrawler_local.delivery import outbox

    original = outbox.render
    monkeypatch.setattr(
        outbox, "render", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("disk full"))
    )
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == 10 and first.newsletter["render_status"] == "error"
    calls = len(server.calls)
    monkeypatch.setattr(outbox, "render", original)
    server.feed_status = 304
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.code == 0 and second.newsletter["id"] == first.newsletter["id"]
    assert second.newsletter["render_status"] == "rendered" and len(server.calls) == calls


def test_source_failure_is_visible_while_pending_work_is_processed(app, server):
    settings, config = app
    server.inference_error = True
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    server.inference_error = False
    server.feed_status = 503
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == 30
    assert second.code == 10 and second.status == "partial" and second.counts.selected == 1


def test_profile_change_reevaluates_rejected_but_never_resends_selected(app, server):
    settings, config = app
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    (config.parent / "profile.txt").write_text(
        "Reader interests: broader software and future technology news including useful innovation."
    )
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == second.code == 0
    assert second.counts.evaluated == 1 and second.newsletter is None


def test_source_limit_is_enforced_even_when_model_keeps_everything(app, server):
    settings, config = app
    items = "".join(
        f"<item><guid>{i}</guid><title>Robot {i}</title><link>https://news.test/{i}</link><description>AI</description></item>"
        for i in range(7)
    )
    server.feed = (
        '<rss version="2.0"><channel><title>Test</title>' + items + "</channel></rss>"
    ).encode()
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0 and result.counts.relevant == 7 and result.counts.selected == 3


def test_interruption_returns_persisted_run_id_and_keeps_work(app, server):
    settings, config = app

    def interrupted(request):
        if request.url.path == "/v1/chat/completions":
            raise KeyboardInterrupt
        return server(request)

    result = run_pipeline(settings, config, transport=httpx.MockTransport(interrupted))
    assert result.code == 1 and result.status == "interrupted" and result.run_id
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        assert (
            repo.one("SELECT status FROM runs WHERE id=?", (result.run_id,))["status"]
            == "interrupted"
        )
        assert repo.one("SELECT count(*) AS n FROM articles")["n"] == 2
