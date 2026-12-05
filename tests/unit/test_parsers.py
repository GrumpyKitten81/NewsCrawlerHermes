from pathlib import Path

import pytest

from newscrawler_local.models import AppError
from newscrawler_local.sources.malaga import parse_malaga
from newscrawler_local.sources.normalize import canonical_url, timestamp
from newscrawler_local.sources.registry import default_sources
from newscrawler_local.sources.rss import parse_rss


def test_rss_titles_dates_and_tracking(feed_bytes):
    source = default_sources()[0]
    articles = parse_rss(feed_bytes, source, 100)
    assert len(articles) == 2
    assert articles[0].published_at == "2026-12-04T09:00:00+00:00"
    assert articles[1].published_at is None
    assert articles[0].url == "https://news.test/a"


def test_atom_summary_fallback_and_relative_link():
    data = (
        b'<feed xmlns="http://www.w3.org/2005/Atom"><title>Test</title><entry><id>urn:abc<'
        b'/id><title>Robot</title><link href="/article"/><content type="html">AI software<'
        b"/content><updated>2026-12-04T10:00:00Z</updated></entry></feed>"
    )
    article = parse_rss(data, default_sources()[0], 10)[0]
    assert article.url == "https://feeds.arstechnica.com/article"
    assert article.content == "AI software"


@pytest.mark.parametrize("data", [b"<html>Access denied</html>", b"broken bytes"])
def test_non_feed_response_is_not_empty_success(data):
    with pytest.raises(AppError):
        parse_rss(data, default_sources()[0], 100)


def test_malaga_distinct_permalinks_and_dates():
    html = (
        b'<div class="row elementoListado noticiaAmpliada"><h1><a href="/noticias/one">One'
        b'</a></h1><div class="subtitular">Robot</div><time datetime="2026-12-04T09:00:00+'
        b'01:00"></time></div><div class="row elementoListado noticiaAmpliada"><h1><a href'
        b'="/noticias/two">Two</a></h1><div class="subtitular">Software</div><time datetim'
        b'e="2026-12-04T11:00:00+01:00"></time></div>'
    )
    source = next(s for s in default_sources() if s.id == "malaga")
    articles = parse_malaga(html, source, 100)
    assert len({a.url for a in articles}) == 2
    assert articles[0].published_at != articles[1].published_at


def test_malaga_listing_url_never_collapses_articles():
    source = next(s for s in default_sources() if s.id == "malaga")
    with pytest.raises(AppError):
        parse_malaga(
            b'<div class="elementoListado noticiaAmpliada"><h1>Missing link</h1></div>', source, 100
        )


def test_url_identity_preserves_semantics():
    assert (
        canonical_url("HTTPS://Example.COM:443/a?utm_source=x&id=3&fbclid=z#part")
        == "https://example.com/a?id=3"
    )
    assert timestamp("2026-12-04 10:00:00") is None
    with pytest.raises(ValueError):
        canonical_url("javascript:alert(1)")


@pytest.mark.parametrize(
    "source", [s for s in default_sources() if s.kind == "rss"], ids=lambda s: s.id
)
def test_synthetic_source_fixtures(source):
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic" / f"{source.id}.xml"
    articles = parse_rss(fixture.read_bytes(), source, 100)
    assert len(articles) == 2
    assert all(a.source_id == source.id and a.title and a.url.startswith("http") for a in articles)


def test_missing_permalink_uses_marked_source_fallback_without_losing_titles():
    data = (
        b'<rss version="2.0"><channel><title>Test</title><item><title>One</title></item><i'
        b"tem><title>Two</title></item></channel></rss>"
    )
    articles = parse_rss(data, default_sources()[0], 100)
    assert len(articles) == 2 and all(a.identity_kind == "fallback" for a in articles)
