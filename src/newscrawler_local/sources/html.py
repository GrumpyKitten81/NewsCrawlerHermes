"""Configurable static HTML extraction without provider-specific selectors."""

from bs4 import BeautifulSoup, Tag

from newscrawler_local.models import AppError, Article
from newscrawler_local.sources.normalize import canonical_url, plain_text, timestamp
from newscrawler_local.sources.registry import SourceConfig


def select_in(block: Tag, selector: str | None) -> Tag | None:
    if selector == ":scope":
        return block
    return block.select_one(selector) if selector else None


def parse_html(content: bytes, source: SourceConfig, limit: int) -> list[Article]:
    selectors = source.html
    if selectors is None:
        raise AppError("HTML-Selektoren fehlen.", category="configuration", code=2)
    soup = BeautifulSoup(content, "html.parser")
    blocks = soup.select(selectors.item_selector)
    articles: list[Article] = []
    listing = canonical_url(source.url)
    for block in blocks[:limit]:
        title_node = select_in(block, selectors.title_selector)
        link_node = select_in(block, selectors.link_selector)
        if title_node is None or link_node is None:
            continue
        title = plain_text(str(title_node), 1000)
        href = link_node.get("href")
        if not title or not isinstance(href, str) or not href.strip():
            continue
        try:
            url = canonical_url(href, source.url)
        except ValueError:
            continue
        if url == listing:
            continue
        teaser = select_in(block, selectors.content_selector)
        date = select_in(block, selectors.date_selector)
        published = timestamp(date.get(selectors.date_attribute)) if date else None
        articles.append(
            Article(
                source_id=source.id,
                title=title,
                content=plain_text(str(teaser)) if teaser else "",
                url=url,
                lang=source.lang,
                published_at=published,
            )
        )
    if not articles:
        raise AppError(
            "HTML enthält keine gültigen Artikel für die konfigurierten Selektoren.",
            category="source_parse",
        )
    return articles
