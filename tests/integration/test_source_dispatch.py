import json
from pathlib import Path

import httpx
import pytest

from newscrawler_local.models import AppError
from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.health import doctor
from newscrawler_local.sources.registry import SourceConfig

pytestmark = pytest.mark.integration


PLUGIN = (
    "from newscrawler_local.models import Article\n\ndef parse(cont"
    "ent, source, limit):\n    return [Article(source_id=source.id"
    ',title="Advertising",content="Same content",url="https://new'
    's.test/item")]\n'
)


def test_plugin_change_invalidates_etag_and_evaluation_cache(app, server):
    settings, config = app
    settings.sources = [
        SourceConfig(
            id="test", name="Private", url="https://news.test/feed", kind="plugin", plugin="custom"
        )
    ]
    folder = config.parent / "source_plugins"
    folder.mkdir()
    plugin = folder / "custom.py"
    plugin.write_text(PLUGIN)

    def conditional(request):
        if request.url.host == "news.test" and "if-none-match" in request.headers:
            server.feed_calls.append(request)
            return httpx.Response(304)
        return server(request)

    transport = httpx.MockTransport(conditional)
    first = run_pipeline(settings, config, transport=transport)
    assert first.code == 0 and first.counts.evaluated == 1 and first.newsletter is None
    repeated = run_pipeline(settings, config, transport=transport)
    assert repeated.counts.evaluated == 0 and len(server.calls) == 1
    plugin.write_text(PLUGIN + "\n# Changed implementation, identical output.\n")
    updated = run_pipeline(settings, config, transport=transport)
    assert updated.counts.evaluated == 1 and len(server.calls) == 2
    assert "if-none-match" not in server.feed_calls[-1].headers
    with Repository(settings.data_path(config) / "newscrawler.sqlite3") as repo:
        assert repo.one("SELECT count(*) AS n FROM articles")["n"] == 1


def test_html_selector_change_invalidates_cached_response(app, server):
    settings, config = app
    html = {
        "item_selector": "article",
        "title_selector": "h2",
        "link_selector": "a",
        "content_selector": ".old",
    }
    settings.sources = [
        SourceConfig.model_validate(
            {
                "id": "test",
                "name": "Website",
                "url": "https://news.test/feed",
                "kind": "html",
                "html": html,
            }
        )
    ]
    server.feed = (
        b'<article><h2><a href="/item">Advertising</a></h2><p class="o'
        b'ld">Same content</p><p class="new">Same content</p></article'
        b">"
    )
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.code == 0 and first.counts.evaluated == 1
    settings.sources = [
        settings.sources[0].model_copy(
            update={
                "html": settings.sources[0].html.model_copy(update={"content_selector": ".new"})
            }
        )
    ]
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.counts.evaluated == 1
    assert "if-none-match" not in server.feed_calls[-1].headers


def test_only_selected_enabled_plugins_execute_and_doctor_does_not_import(app, server):
    settings, config = app
    folder = config.parent / "source_plugins"
    folder.mkdir()
    (folder / "unselected.py").write_text('raise RuntimeError("MUST_NOT_EXECUTE")')
    settings.sources.extend(
        [
            SourceConfig(
                id="other",
                name="Other",
                url="https://news.test/other",
                kind="plugin",
                plugin="unselected",
            ),
            SourceConfig(
                id="off",
                name="Off",
                url="https://news.test/off",
                kind="plugin",
                plugin="missing",
                enabled=False,
            ),
        ]
    )
    report, code = doctor(settings, config, inference=False, transport=httpx.MockTransport(server))
    assert code == 0 and all(c["status"] == "ok" for c in report["checks"])
    result = run_pipeline(
        settings, config, source_ids=["test"], transport=httpx.MockTransport(server)
    )
    assert result.code == 0 and len(server.feed_calls) == 1
    # An unselected missing plugin is not imported and does not block the targeted run.
    (folder / "unselected.py").unlink()
    assert (
        run_pipeline(
            settings, config, source_ids=["test"], transport=httpx.MockTransport(server)
        ).code
        == 0
    )


def test_source_failure_keeps_other_source_types_working(app, server):
    settings, config = app
    folder = config.parent / "source_plugins"
    folder.mkdir()
    (folder / "broken.py").write_text('def parse(*args): raise RuntimeError("PRIVATE_DETAIL")')
    settings.sources.append(
        SourceConfig(
            id="broken",
            name="Broken",
            url="https://news.test/broken",
            kind="plugin",
            plugin="broken",
        )
    )
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 10 and result.counts.selected == 1
    assert result.errors[0]["category"] == "source_plugin"
    assert "PRIVATE_DETAIL" not in result.model_dump_json()
    settings.sources = [settings.sources[0]]
    assert run_pipeline(settings, config, transport=httpx.MockTransport(server)).code == 0


def test_html_uses_redirect_destination_as_link_base(app, server):
    settings, config = app
    settings.sources = [
        SourceConfig.model_validate(
            {
                "id": "test",
                "name": "Web",
                "url": "https://news.test/start",
                "kind": "html",
                "html": {"item_selector": "article", "title_selector": "h2", "link_selector": "a"},
            }
        )
    ]

    def handler(request):
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "/news/"})
        if request.url.path == "/news/":
            return httpx.Response(
                200, content=b'<article><h2><a href="one">Robotics</a></h2></article>'
            )
        return server(request)

    result = run_pipeline(settings, config, transport=httpx.MockTransport(handler))
    assert result.code == 0 and result.counts.selected == 1
    snapshot = json.loads(Path(result.newsletter["files"]["json"]).read_text())
    assert snapshot["items"][0]["url"] == "https://news.test/news/one"


def test_no_sources_fail_before_network_or_storage(app):
    settings, config = app
    settings.sources = []

    def forbidden(request):
        raise AssertionError("Network must not be used")

    with pytest.raises(AppError) as error:
        run_pipeline(settings, config, transport=httpx.MockTransport(forbidden))
    assert error.value.code == 2


def test_plugin_directory_can_be_explicit_and_outside_config(app, server, tmp_path_factory):
    settings, config = app
    directory = tmp_path_factory.mktemp("operator-private")
    (directory / "custom.py").write_text(PLUGIN)
    settings.plugins.directory = str(directory)
    settings.sources = [
        SourceConfig(
            id="test", name="Custom", url="https://news.test/feed", kind="plugin", plugin="custom"
        )
    ]
    result = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert result.code == 0 and result.counts.fetched == 1 and result.counts.evaluated == 1
    assert not (config.parent / "source_plugins").exists()
