"""Source contracts only: concrete URLs and rules belong in private configuration."""

from typing import Literal
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator
from soupsieve import SelectorSyntaxError


class HTMLConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    item_selector: str
    title_selector: str
    link_selector: str
    content_selector: str | None = None
    date_selector: str | None = None
    date_attribute: str = Field(default="datetime", min_length=1)

    @field_validator(
        "item_selector", "title_selector", "link_selector", "content_selector", "date_selector"
    )
    @classmethod
    def valid_selector(cls, value: str | None) -> str | None:
        if value is not None:
            if not value.strip():
                raise ValueError("CSS selectors must not be empty")
            try:
                BeautifulSoup("", "html.parser").select(value)
            except SelectorSyntaxError as exc:
                raise ValueError("Invalid CSS selector") from exc
        return value


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    name: str
    url: str
    kind: Literal["rss", "html", "plugin"] = "rss"
    lang: str = "en"
    enabled: bool = True
    rules: str = ""
    html: HTMLConfig | None = None
    plugin: str | None = Field(default=None, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    options: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("an HTTP(S) source URL without credentials is required")
        return value

    @model_validator(mode="after")
    def parser_configuration(self) -> "SourceConfig":
        if self.kind == "html" and self.html is None:
            raise ValueError("HTML sources require selectors")
        if self.kind != "html" and self.html is not None:
            raise ValueError("HTML selectors require kind=html")
        if self.kind == "plugin" and self.plugin is None:
            raise ValueError("Plugin sources require a plugin name")
        if self.kind != "plugin" and (self.plugin is not None or self.options):
            raise ValueError("Plugin settings require kind=plugin")
        return self
