"""Málaga HTML parser; require an actual article permalink, never the listing URL."""

from bs4 import BeautifulSoup

from newscrawler_local.models import AppError, Article
from newscrawler_local.sources.normalize import canonical_url, plain_text, timestamp
from newscrawler_local.sources.registry import SourceConfig


def parse_malaga(content: bytes, source: SourceConfig, limit: int) -> list[Article]:
    soup = BeautifulSoup(content, "html.parser")
    blocks = soup.select(".elementoListado.noticiaAmpliada")
    if not blocks:
        raise AppError(
            "Málaga-Seitenstruktur enthält keine bekannten Nachrichtenblöcke.",
            category="source_parse",
        )
    articles = []
    for block in blocks[:limit]:
        heading = block.select_one("h1, h2, h3")
        link = heading.select_one("a[href]") if heading else None
        link = link if link is not None else block.select_one("a[href]")
        if not heading or not link:
            continue
        try:
            url = canonical_url(str(link.get("href", "")), source.url)
        except ValueError:
            continue
        if url == canonical_url(source.url):
            continue
        date = block.select_one("time[datetime]")
        teaser = block.select_one(".subtitular")
        articles.append(
            Article(
                source_id=source.id,
                title=plain_text(str(heading), 1000),
                content=plain_text(str(teaser)) if teaser else "",
                url=url,
                lang=source.lang,
                published_at=timestamp(date.get("datetime")) if date else None,
            )
        )
    if not articles:
        raise AppError(
            "Málaga-Nachrichten enthalten keine sicheren Artikelpermalinks.",
            category="source_parse",
        )
    return articles
