from pathlib import Path

import pytest

from newscrawler_local.models import AppError
from newscrawler_local.sources.normalize import canonical_url, timestamp
from newscrawler_local.sources.registry import SourceConfig
from newscrawler_local.sources.rss import parse_rss


def source():
    return SourceConfig(id="demo", name="Example feed", url="https://example.test/feed.xml")


def test_rss_titles_dates_and_tracking(feed_bytes):
    articles = parse_rss(feed_bytes, source(), 100)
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
    article = parse_rss(data, source(), 10)[0]
    assert article.url == "https://example.test/article"
    assert article.content == "AI software"


@pytest.mark.parametrize("data", [b"<html>Access denied</html>", b"broken bytes"])
def test_non_feed_response_is_not_empty_success(data):
    with pytest.raises(AppError):
        parse_rss(data, source(), 100)


def test_url_identity_preserves_semantics():
    assert (
        canonical_url("HTTPS://Example.COM:443/a?utm_source=x&id=3&fbclid=z#part")
        == "https://example.com/a?id=3"
    )
    assert timestamp("2026-12-04 10:00:00") is None
    with pytest.raises(ValueError):
        canonical_url("javascript:alert(1)")


@pytest.mark.parametrize("format_name", ["rss", "atom"])
def test_synthetic_source_fixtures(format_name):
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic" / f"{format_name}.xml"
    articles = parse_rss(fixture.read_bytes(), source(), 100)
    assert len(articles) == 2
    assert all(
        a.source_id == source().id and a.title and a.url.startswith("http") for a in articles
    )


def test_missing_permalink_uses_marked_source_fallback_without_losing_titles():
    data = (
        b'<rss version="2.0"><channel><title>Test</title><item><title>One</title></item><i'
        b"tem><title>Two</title></item></channel></rss>"
    )
    articles = parse_rss(data, source(), 100)
    assert len(articles) == 2 and all(a.identity_kind == "fallback" for a in articles)
