"""Reproducible, sanitized exports from the persisted newsletter snapshot."""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path

import nh3
from jinja2 import Environment, StrictUndefined
from markupsafe import Markup

from newscrawler_local.models import AppError, Record
from newscrawler_local.sources.normalize import canonical_url, plain_text


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as handle:
            temporary = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def diagnostic_category(status: str) -> str:
    if status == "irrelevant":
        return "Rejected"
    if status in {"round_excluded", "final_excluded", "quota_excluded"}:
        return "Optimization"
    if status == "evaluation_error":
        return "Technical error"
    return "Diagnostic"


def diagnostic_entries(snapshot: Record) -> list[Record]:
    entries = []
    for item in snapshot.get("diagnostics", []):
        url = None
        if item.get("url"):
            try:
                url = canonical_url(item["url"])
            except ValueError:
                pass
        entries.append({
            **item,
            "source_name": item.get("source_name", "Unknown source"),
            "category": diagnostic_category(item["status"]),
            "url": url,
        })
    return entries


def html(snapshot: Record) -> str:
    digest = {**snapshot, "items": [], "diagnostics": diagnostic_entries(snapshot)}
    for item in snapshot["items"]:
        safe = nh3.clean(
            item["content"],
            tags={"p", "br", "em", "strong", "ul", "ol", "li", "code"},
            attributes={},
            clean_content_tags={"script", "style"},
            url_schemes={"https", "http"},
        )
        digest["items"].append(
            {**item, "url": canonical_url(item["url"]), "content_html": Markup(safe)}
        )
    template = (
        files("newscrawler_local")
        .joinpath("templates/newsletter.html.j2")
        .read_text(encoding="utf-8")
    )
    environment = Environment(autoescape=True, undefined=StrictUndefined)
    return environment.from_string(template).render(digest=digest)


def markdown(snapshot: Record) -> str:
    lines = [
        "# News digest (NewsCrawler Hermes)",
        "",
        str(snapshot["created_at"]) + " · NewsCrawler Hermes",
        "",
    ]
    for item in snapshot["items"]:
        title = re.sub(r"([\\`*_{}\[\]<>#!|])", r"\\\1", plain_text(item["title"], 1000))
        url = canonical_url(item["url"]).replace("<", "%3C").replace(">", "%3E")
        lines.extend(
            [
                f"## [{title}](<{url}>)",
                "",
                plain_text(item["source_name"]),
                "",
                plain_text(item["content"]),
                "",
            ]
        )
    diagnostics = diagnostic_entries(snapshot)
    if diagnostics:
        lines.extend(["", f"## Diagnostics: rejected articles ({len(diagnostics)})", ""])
    for item in diagnostics:
        title = re.sub(r"([\\`*_{}\[\]<>#!|])", r"\\\1", plain_text(item["title"]))
        source = plain_text(item["source_name"])
        url = item["url"]
        if url:
            url = url.replace("<", "%3C").replace(">", "%3E")
            title = f"[{title}](<{url}>)"
        reason = " — " + plain_text(item["reason"]) if item.get("reason") else ""
        lines.append(
            f"- [{source}] [{item['category']}] {title} ({item['status']}){reason}"
        )
    return "\n".join(lines)


def render(snapshot: Record, directory: Path, formats: list[str]) -> dict[str, str]:
    if not re.fullmatch(r"newsletter-[a-f0-9]{32}", snapshot["id"]):
        raise AppError("Invalid newsletter ID.", category="export")
    destination = directory / snapshot["id"]
    outputs: dict[str, tuple[str, Callable[[], str]]] = {
        "html": ("html", lambda: html(snapshot)),
        "markdown": ("md", lambda: markdown(snapshot)),
        "json": ("json", lambda: json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"),
    }
    paths = {}
    for format_name in formats:
        suffix, produce = outputs[format_name]
        path = (destination / f"digest.{suffix}").resolve()
        atomic_write(path, produce())
        paths[format_name] = str(path)
    return paths
