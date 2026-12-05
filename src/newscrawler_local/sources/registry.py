"""Explicit, stable source definitions adapted from ../NewsCrawler/plugins."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    name: str
    url: str
    kind: Literal["rss", "html"] = "rss"
    lang: str = "en"
    enabled: bool = True
    rules: str = ""

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("a public HTTP(S) feed URL without credentials is required")
        return value


def default_sources() -> list[SourceConfig]:
    rows = [
        ("ars", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "en"),
        ("cnn", "CNN Tech", "http://rss.cnn.com/rss/cnn_tech.rss", "en"),
        ("entrepreneur", "Entrepreneur", "https://www.entrepreneur.com/latest.rss", "en"),
        ("golem", "Golem.de", "https://rss.golem.de/rss.php?feed=RSS2.0", "de"),
        (
            "handelsblatt",
            "Handelsblatt Technologie",
            "https://www.handelsblatt.com/contentexport/feed/technologie",
            "de",
        ),
        ("heise", "Heise Online", "https://www.heise.de/rss/heise-atom.xml", "de"),
        ("malaga", "Malaga.es Noticias", "https://www.malaga.es/noticias/?cache=68088", "es"),
        ("ntv", "NTV Wirtschaft", "https://www.n-tv.de/wirtschaft/rss", "de"),
        ("wired", "Wired", "https://www.wired.com/feed/rss", "en"),
    ]
    rules = {
        "heise": 'Exclude "heise-Angebot" and advertising.',
        "golem": 'Exclude "g+" paid content and advertising.',
    }
    return [
        SourceConfig(
            id=i,
            name=n,
            url=u,
            lang=language,
            kind="html" if i == "malaga" else "rss",
            rules=rules.get(i, ""),
        )
        for i, n, u, language in rows
    ]
