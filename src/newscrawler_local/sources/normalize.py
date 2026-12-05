"""Conservative URL, text, and UTC timestamp normalization."""

import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

TRACKING = {"fbclid", "gclid", "dclid", "mc_cid", "mc_eid"}


def canonical_url(value: str, base: str = "") -> str:
    url = urlsplit(urljoin(base, value.strip()))
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
        raise ValueError("Invalid article URL")
    port = url.port
    hostname = url.hostname.lower()
    if ":" in hostname:
        hostname = f"[{hostname}]"
    netloc = (
        hostname
        if port is None or (url.scheme, port) in {("http", 80), ("https", 443)}
        else f"{hostname}:{port}"
    )
    query = [
        (k, v)
        for k, v in parse_qsl(url.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING
    ]
    return urlunsplit((url.scheme.lower(), netloc, url.path or "/", urlencode(query), ""))


def plain_text(value: str, limit: int = 12000) -> str:
    soup = BeautifulSoup(value[: limit * 4], "html.parser")
    for tag in soup(["script", "style", "iframe"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:limit]


def timestamp(value: object) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(text)
        except (ValueError, TypeError, OverflowError):
            return None
    # Preserve uncertainty: naive source timestamps are not silently labelled UTC.
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC).isoformat(timespec="seconds")
