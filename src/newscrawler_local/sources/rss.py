"""Pure RSS/Atom parser; feedparser receives bytes, never a URL."""

import feedparser

from newscrawler_local.models import AppError, Article
from newscrawler_local.sources.normalize import canonical_url, plain_text, timestamp
from newscrawler_local.sources.registry import SourceConfig


def parse_rss(content: bytes, source: SourceConfig, limit: int) -> list[Article]:
    feed = feedparser.parse(content)
    if feed.bozo and not feed.entries:
        raise AppError("RSS/Atom konnte nicht gelesen werden.", category="source_parse")
    if not feed.get("version") and not feed.entries:
        raise AppError("Antwort ist kein RSS/Atom-Feed.", category="source_parse")
    articles = []
    for entry in feed.entries[:limit]:
        summary = str(entry.get("summary", entry.get("description", "")))
        if not summary and entry.get("content"):
            summary = str(entry.content[0].get("value", ""))
        title = plain_text(str(entry.get("title", "")), 1000) or plain_text(summary, 100)
        raw_link = str(entry.get("link") or "")
        if not raw_link and str(entry.get("id", "")).startswith(("http://", "https://")):
            raw_link = str(entry["id"])
        identity_kind = "url" if raw_link else "fallback"
        try:
            url = canonical_url(raw_link or source.url, source.url)
        except ValueError:
            continue
        if not title:
            continue
        articles.append(
            Article(
                source_id=source.id,
                title=title,
                content=plain_text(summary),
                url=url,
                lang=source.lang,
                guid=str(entry.id) if entry.get("id") else None,
                identity_kind=identity_kind,
                published_at=timestamp(entry.get("published") or dict.get(entry, "updated")),
            )
        )
    return articles
