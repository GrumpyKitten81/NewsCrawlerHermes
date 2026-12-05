from pathlib import Path

import pytest
from pydantic import ValidationError

from newscrawler_local.models import AppError
from newscrawler_local.settings import Settings
from newscrawler_local.sources.dispatcher import prepare
from newscrawler_local.sources.html import parse_html
from newscrawler_local.sources.registry import SourceConfig


def html_source(**selectors):
    return SourceConfig.model_validate(
        {
            "id": "web",
            "name": "Example",
            "url": "https://example.test/news/",
            "kind": "html",
            "html": {
                "item_selector": "article",
                "title_selector": "h2",
                "link_selector": "a[href]",
                **selectors,
            },
        }
    )


@pytest.mark.parametrize(
    "content,selectors",
    [
        (
            (
                b'<article><h2><a href="one">One</a></h2><p>First</p><time dat'
                b'etime="2026-01-02T10:00:00+01:00"></time></article><article>'
                b'<h2><a href="/two?utm_source=x">Two</a></h2><p>Second</p></a'
                b"rticle>"
            ),
            {"content_selector": "p", "date_selector": "time"},
        ),
        (
            (
                b'<div class="card"><a class="headline" href="one">One</a><spa'
                b'n class="teaser">First</span></div><div class="card"><a clas'
                b's="headline" href="/two">Two</a></div>'
            ),
            {
                "item_selector": ".card",
                "title_selector": ".headline",
                "content_selector": ".teaser",
            },
        ),
    ],
)
def test_generic_html_layouts_and_distinct_permalinks(content, selectors):
    rows = parse_html(content, html_source(**selectors), 100)
    assert [a.title for a in rows] == ["One", "Two"]
    assert [a.url for a in rows] == ["https://example.test/news/one", "https://example.test/two"]
    if selectors.get("date_selector"):
        assert rows[0].published_at == "2026-01-02T09:00:00+00:00"
        assert rows[1].published_at is None
    assert rows[0].content == "First" and rows[1].content in {"Second", ""}


@pytest.mark.parametrize(
    "body",
    [
        b"<html>No news</html>",
        b"<article><h2>No link</h2></article>",
        b'<article><h2><a href="javascript:bad()">Unsafe</a></h2></article>',
        b'<article><h2><a href="/news/">Listing</a></h2></article>',
        b'<article><h2><a href="#fragment">Fragment</a></h2></article>',
    ],
)
def test_html_invalid_or_missing_articles_are_visible(body):
    with pytest.raises(AppError, match="HTML"):
        parse_html(body, html_source(), 10)


def test_html_limit_and_invalid_individual_items():
    body = (
        b'<article><h2><a href="/one">One</a></h2></article><article><'
        b'h2>No link</h2></article><article><h2><a href="/three">Three'
        b"</a></h2></article>"
    )
    assert len(parse_html(body, html_source(), 2)) == 1
    assert len(parse_html(body, html_source(), 3)) == 2


@pytest.mark.parametrize("selector", ["", "[broken"])
def test_invalid_selectors_rejected_before_fetch(selector):
    with pytest.raises(ValidationError):
        html_source(item_selector=selector)


@pytest.mark.parametrize(
    "values",
    [
        {"kind": "html"},
        {"kind": "plugin"},
        {"kind": "plugin", "plugin": "../outside"},
        {"kind": "plugin", "plugin": "/absolute"},
        {"kind": "rss", "plugin": "custom"},
        {
            "kind": "rss",
            "html": {"item_selector": "article", "title_selector": "h2", "link_selector": "a"},
        },
    ],
)
def test_source_kind_contract(values):
    with pytest.raises(ValidationError):
        SourceConfig.model_validate(
            {"id": "demo", "name": "Example", "url": "https://example.test/feed", **values}
        )


PLUGIN = (
    "from newscrawler_local.models import Article\n\ndef parse(cont"
    "ent, source, limit):\n    return [Article(source_id=source.id"
    ',title="Private parser",content="Test content",url="/one")]\n'
)


def plugin_source():
    return SourceConfig(
        id="private",
        name="Private example",
        url="https://example.test/news/",
        kind="plugin",
        plugin="custom",
    )


def test_plugin_explicit_code_revision_no_import_side_effect_in_prepare(tmp_path):
    path = tmp_path / "custom.py"
    marker = tmp_path / "loaded"
    path.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n" + PLUGIN)
    prepared = prepare(plugin_source(), tmp_path)
    assert not marker.exists()
    first = prepared.parse(b"input", 10)
    assert marker.exists() and first[0].url == "https://example.test/one"
    old = prepared.revision
    path.write_text(path.read_text().replace("Private parser", "Updated parser"))
    changed = prepare(plugin_source(), tmp_path)
    assert changed.revision != old
    assert changed.parse(b"input", 10)[0].title == "Updated parser"


@pytest.mark.parametrize(
    "code",
    [
        'raise RuntimeError("PRIVATE_DETAIL")',
        "def parse(*args): return [] if False else {}",
        'def parse(*args): return [{"url":"https://example.test"}]',
        "def parse(*args): return [None]",
        "parse = 1",
        PLUGIN.replace("source.id", '"wrong-source"'),
        PLUGIN.replace('"/one"', '"javascript:bad()"'),
        PLUGIN.replace('"/one"', "source.url"),
        PLUGIN.replace("return [Article", "return [Article").replace('"/one")]', '"/one")]*20'),
        "def parse(: syntax error",
        'raise SystemExit("PRIVATE_DETAIL")',
    ],
)
def test_plugin_failure_is_sanitized_and_categorized(tmp_path, code):
    (tmp_path / "custom.py").write_text(code)
    with pytest.raises(AppError) as error:
        prepare(plugin_source(), tmp_path).parse(b"data", 10)
    assert error.value.category == "source_plugin" and "PRIVATE_DETAIL" not in str(error.value)


def test_missing_plugin_is_configuration_error(tmp_path):
    with pytest.raises(AppError) as error:
        prepare(plugin_source(), tmp_path)
    assert error.value.code == 2
    assert plugin_source().id in str(error.value)


def test_plugin_symlink_cannot_escape_directory(tmp_path):
    external = tmp_path / "outside.py"
    external.write_text(PLUGIN)
    folder = tmp_path / "plugins"
    folder.mkdir()
    try:
        (folder / "custom.py").symlink_to(external)
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises(AppError):
        prepare(plugin_source(), folder)


def test_plugin_template_and_future_dataclass_are_loadable(tmp_path):
    template = Path(
        "src/newscrawler_local/defaults/source_templates/custom_site.py.example"
    ).read_text()
    (tmp_path / "custom.py").write_text(
        (
            "from __future__ import annotations\nfrom dataclasses import d"
            "ataclass\n@dataclass\nclass Extra:\n    title: str\n"
        )
        + template.replace(
            '"""Trusted local parser template; no network or other I/O during import/parsing."""',
            "",
        )
    )
    rows = prepare(plugin_source(), tmp_path).parse(
        b'<article><h2><a href="/one">One</a></h2></article>', 10
    )
    assert rows[0].title == "One"


def test_empty_defaults_never_include_providers():
    assert Settings().sources == []
    for name in ["config.example.toml", "src/newscrawler_local/defaults/config.example.toml"]:
        import tomllib

        assert tomllib.loads(Path(name).read_text())["sources"] == []


def test_html_article_block_can_itself_be_the_link():
    source = html_source(item_selector="a.card", title_selector=":scope", link_selector=":scope")
    rows = parse_html(
        b'<a class="card" href="/one">One</a><a class="card" href="/two">Two</a>', source, 10
    )
    assert [r.title for r in rows] == ["One", "Two"]
    assert rows[0].url == "https://example.test/one"
