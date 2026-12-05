"""Built-in parsers and explicitly selected, trusted local Python parsers."""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass
from pathlib import Path

from newscrawler_local.models import AppError, Article, fingerprint
from newscrawler_local.sources.html import parse_html
from newscrawler_local.sources.normalize import canonical_url, plain_text, timestamp
from newscrawler_local.sources.registry import SourceConfig
from newscrawler_local.sources.rss import parse_rss


@dataclass(frozen=True)
class PreparedSource:
    source: SourceConfig
    revision: str
    path: Path | None = None
    code: bytes | None = None

    def parse(self, content: bytes, limit: int, *, base_url: str | None = None) -> list[Article]:
        source = self.source.model_copy(update={"url": base_url}) if base_url else self.source
        if self.source.kind == "rss":
            return parse_rss(content, source, limit)
        if self.source.kind == "html":
            return parse_html(content, source, limit)
        try:
            # Trusted operator-owned code, never feed or model content. Compile the exact
            # bytes that were fingerprinted, avoiding stale timestamp-based .pyc caches.
            module = types.ModuleType("newscrawler_private_" + self.revision)
            module.__file__ = str(self.path)
            sys.modules[module.__name__] = module
            try:
                exec(compile(self.code or b"", str(self.path), "exec"), module.__dict__)
                parser = getattr(module, "parse", None)
                if not callable(parser):
                    raise ValueError("Plugin must expose parse")
                result = parser(content, source, limit)
            finally:
                sys.modules.pop(module.__name__, None)
            if not isinstance(result, list) or len(result) > limit:
                raise ValueError("Invalid parser result")
            articles = []
            for item in result:
                if not isinstance(item, Article):
                    raise ValueError("Plugin must return Article objects")
                article = Article.model_validate(item.model_dump(), strict=True)
                if article.source_id != self.source.id or not article.title.strip():
                    raise ValueError("Invalid article identity")
                url = canonical_url(article.url, source.url)
                if url == canonical_url(source.url):
                    raise ValueError("Plugin must return article permalinks")
                title = plain_text(article.title, 1000)
                if not title:
                    raise ValueError("Missing title")
                articles.append(
                    article.model_copy(
                        update={
                            "url": url,
                            "title": title,
                            "content": plain_text(article.content),
                            "published_at": timestamp(article.published_at),
                        }
                    )
                )
            return articles
        except (Exception, SystemExit) as exc:
            # Plugin exception messages may contain private options, URLs or content.
            raise AppError(
                "Privater Parser konnte nicht geladen werden oder liefert ungültige Artikel.",
                category="source_plugin",
            ) from exc


def prepare(source: SourceConfig, directory: Path) -> PreparedSource:
    path = None
    code = None
    if source.kind == "plugin":
        try:
            base = directory.resolve()
            path = (base / f"{source.plugin}.py").resolve()
            if not path.is_relative_to(base) or path.stat().st_size > 1_000_000:
                raise ValueError("Invalid plugin file")
            code = path.read_bytes()
        except (OSError, ValueError, RuntimeError) as exc:
            raise AppError(
                f"Quelle {source.id}: Konfigurierter privater Parser fehlt oder ist nicht lesbar.",
                category="configuration",
                code=2,
            ) from exc
    revision = fingerprint(["source-parser-v1", source.model_dump(), code.hex() if code else None])
    return PreparedSource(source, revision, path, code)


def revisions(
    sources: list[SourceConfig], selected: dict[str, PreparedSource], directory: Path
) -> dict[str, str]:
    result = {}
    for source in sources:
        if not source.enabled:
            continue
        if source.id in selected:
            result[source.id] = selected[source.id].revision
        else:
            # Fingerprinting an enabled but unselected plugin does not execute it.
            # Missing unselected plugins must not prevent a targeted run.
            try:
                result[source.id] = prepare(source, directory).revision
            except AppError:
                result[source.id] = fingerprint([source.model_dump(), "unavailable"])
    return result
