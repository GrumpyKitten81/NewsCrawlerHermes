"""Pure input and output contracts, shared by every entry point."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Record = dict[str, Any]


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


class AppError(Exception):
    def __init__(self, message: str, *, category: str = "runtime", code: int = 1):
        super().__init__(message)
        self.category = category
        self.code = code


class Article(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_id: str
    title: str
    content: str = ""
    url: str
    lang: str = "en"
    guid: str | None = None
    identity_kind: Literal["url", "fallback"] = "url"
    published_at: str | None = None
    fetched_at: str = Field(default_factory=utcnow)
    legacy_hash: str | None = None
    legacy_relevant: bool | None = None
    legacy_published_raw: str | None = None
    legacy_extracted_raw: str | None = None
    title_en: str | None = None


class Counts(BaseModel):
    fetched: int = 0
    new: int = 0
    evaluated: int = 0
    relevant: int = 0
    selected: int = 0


class RunResult(BaseModel):
    schema_version: str = "1.0"
    run_id: str | None = None
    status: Literal["running", "succeeded", "partial", "failed", "interrupted", "skipped"] = (
        "running"
    )
    counts: Counts = Field(default_factory=Counts)
    newsletter: Record | None = None
    errors: list[Record] = Field(default_factory=list)
    trace: Record | None = None
    code: int = 0

    def public(self) -> Record:
        return self.model_dump(exclude={"code"})
