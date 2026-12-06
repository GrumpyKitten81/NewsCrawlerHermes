"""Versioned TOML settings. Loading does not contact services or load secrets."""

import os
import re
import tomllib
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from newscrawler_local.sources.registry import SourceConfig

PositiveInt = Annotated[int, Field(gt=0)]
OutputFormat = Literal["html", "markdown", "json"]


def default_output_formats() -> list[OutputFormat]:
    return ["html", "markdown", "json"]


class ConfigurationError(ValueError):
    """Safe user-facing error without raw settings values or credentials."""


class SettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)


class InferenceSettings(SettingsModel):
    provider: Literal["local", "openrouter"] = "local"
    allow_cloud: bool = False
    base_url: str = "http://127.0.0.1:8080/v1"
    api_key_file: str | None = None
    api_key_file_variable: str | None = None
    max_input_chars: PositiveInt = 24000
    max_output_tokens: PositiveInt = 2048
    model_revision: str = ""
    reasoning_effort: Literal["none", "low", "medium", "high"] | None = None
    model: Annotated[str, Field(min_length=1)] = "qwen3.8-flash-next-iq3_s"
    api_key_env: str = "NEWSCRAWLER_STRATA_API_KEY"
    require_api_key: bool = True
    output_mode: Literal["validated_json", "json_schema"] = "validated_json"
    connect_timeout_seconds: PositiveInt = 5
    read_timeout_seconds: PositiveInt = 180
    max_retries: Annotated[int, Field(ge=0, le=5)] = 2
    max_batch_articles: PositiveInt = 20
    max_parallel_requests: Literal[1] = 1

    @model_validator(mode="after")
    def selected_endpoint(self) -> "InferenceSettings":
        value = self.base_url
        if self.provider == "openrouter":
            if not self.allow_cloud or value != "https://openrouter.ai/api/v1":
                raise ValueError(
                    "OpenRouter requires explicit cloud consent and its HTTPS endpoint"
                )
            if not self.require_api_key:
                raise ValueError("OpenRouter requires authentication")
            if "/" not in self.model or self.model.startswith("openrouter/"):
                raise ValueError("Select an explicit OpenRouter model")
            if self.api_key_env == "NEWSCRAWLER_STRATA_API_KEY":
                self.api_key_env = "NEWSCRAWLER_OPENROUTER_API_KEY"
            return self
        if self.allow_cloud:
            raise ValueError("Cloud consent requires provider=openrouter")
        url = urlsplit(value)
        if (
            url.scheme not in {"http", "https"}
            or url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
            or url.path.rstrip("/") != "/v1"
        ):
            raise ValueError("a loopback HTTP(S) endpoint ending in /v1 is required")
        # Accessing port also validates its syntax and range.
        if url.port is None:
            raise ValueError("an explicit local port is required")
        self.base_url = value.rstrip("/")
        return self

    @field_validator("api_key_env")
    @classmethod
    def dedicated_secret(cls, value: str) -> str:
        if not re.fullmatch(r"NEWSCRAWLER_[A-Z0-9_]+", value):
            raise ValueError("use a dedicated NEWSCRAWLER_ environment variable")
        return value


class ScheduleSettings(SettingsModel):
    daily_times: list[str] = Field(default_factory=lambda: ["09:00", "12:00", "18:00"])
    catch_up: Literal["latest"] = "latest"
    run_on_start: bool = False

    @field_validator("daily_times")
    @classmethod
    def valid_times(cls, values: list[str]) -> list[str]:
        if not values or len(set(values)) != len(values):
            raise ValueError("schedule times must be nonempty and unique")
        if any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value) for value in values):
            raise ValueError("schedule times must use HH:MM")
        return sorted(values)


class ProfileSettings(SettingsModel):
    file: str = "profile.txt"

    @field_validator("file")
    @classmethod
    def nonempty_path(cls, value: str) -> str:
        if not value.strip() or "\0" in value:
            raise ValueError("a profile path is required")
        return value


class StorageSettings(SettingsModel):
    data_dir: str | None = None
    retention_months: PositiveInt = 6
    identity_retention_months: PositiveInt = 12


class OutputSettings(SettingsModel):
    directory: str | None = None
    max_per_source: PositiveInt = 3
    formats: list[OutputFormat] = Field(default_factory=default_output_formats)
    include_rejected: bool = False

    @field_validator("formats")
    @classmethod
    def unique_formats(cls, values: list[OutputFormat]) -> list[OutputFormat]:
        if not values or len(values) != len(set(values)):
            raise ValueError("output formats must be nonempty and unique")
        return values


class SMTPSettings(SettingsModel):
    enabled: bool = False
    host: str = ""
    port: Annotated[int, Field(gt=0, le=65535)] = 587
    tls: Literal["starttls", "tls"] = "starttls"
    username: str = ""
    password_env: str = "NEWSCRAWLER_SMTP_PASSWORD"
    sender: str = ""
    recipients: list[str] = Field(default_factory=list)
    timeout_seconds: PositiveInt = 30

    @model_validator(mode="after")
    def complete_delivery(self) -> "SMTPSettings":
        if self.enabled and (not self.host or not self.sender or not self.recipients):
            raise ValueError("SMTP requires host, sender and recipients")
        for address in [self.sender, *self.recipients]:
            if address and ("@" not in address or any(c in address for c in "\r\n\0")):
                raise ValueError("Invalid mail address")
        if not re.fullmatch(r"NEWSCRAWLER_[A-Z0-9_]+", self.password_env):
            raise ValueError("Use a dedicated SMTP password environment variable")
        return self


class HTTPSettings(SettingsModel):
    timeout_seconds: PositiveInt = 30
    max_bytes: PositiveInt = 4_000_000
    max_articles_per_source: PositiveInt = 100
    max_redirects: Annotated[int, Field(ge=0, le=10)] = 5
    max_retries: Annotated[int, Field(ge=0, le=5)] = 2


class RuntimeSettings(SettingsModel):
    run_timeout_seconds: PositiveInt = 1800
    max_pending_articles: PositiveInt = 1000
    stop_grace_seconds: PositiveInt = 15


class PluginSettings(SettingsModel):
    directory: str = "source_plugins"


class Settings(SettingsModel):
    config_version: Literal[1] = 1
    mode: Literal["external", "service"] = "external"
    timezone: str = "Europe/Madrid"
    inference: InferenceSettings = Field(default_factory=InferenceSettings)
    schedule: ScheduleSettings = Field(default_factory=ScheduleSettings)
    profile: ProfileSettings = Field(default_factory=ProfileSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    output: OutputSettings = Field(default_factory=OutputSettings)
    smtp: SMTPSettings = Field(default_factory=SMTPSettings)
    http: HTTPSettings = Field(default_factory=HTTPSettings)
    runtime: RuntimeSettings = Field(default_factory=RuntimeSettings)
    sources: list[SourceConfig] = Field(default_factory=list)
    plugins: PluginSettings = Field(default_factory=PluginSettings)

    @field_validator("sources")
    @classmethod
    def unique_sources(cls, values: list[SourceConfig]) -> list[SourceConfig]:
        if len({s.id for s in values}) != len(values):
            raise ValueError("Source IDs must be unique")
        return values

    @model_validator(mode="after")
    def retention_order(self) -> "Settings":
        if self.storage.identity_retention_months < self.storage.retention_months:
            raise ValueError("Identity retention must cover content retention")
        return self

    def resolve(self, value: str, config_path: Path) -> Path:
        if value.startswith("~") and len(value) > 1 and value[1] not in {"/", chr(92)}:
            raise ConfigurationError("Benannte Benutzerpfade (~user) werden nicht unterstützt.")
        path = Path(value).expanduser()
        return (path if path.is_absolute() else config_path.resolve().parent / path).resolve()

    def data_path(self, config_path: Path) -> Path:
        from newscrawler_local.paths import AppPaths

        return (
            self.resolve(self.storage.data_dir, config_path)
            if self.storage.data_dir
            else AppPaths.default().data_dir
        )

    def output_path(self, config_path: Path) -> Path:
        return (
            self.resolve(self.output.directory, config_path)
            if self.output.directory
            else self.data_path(config_path) / "newsletters"
        )

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("unknown IANA timezone") from exc
        return value

    def profile_path(self, config_path: Path) -> Path:
        return self.resolve(self.profile.file, config_path)


def load_settings(path: Path, overrides: dict[str, object] | None = None) -> Settings:
    """Load exactly the specified file; never search other projects or load .env."""
    try:
        with path.open("rb") as stream:
            raw = tomllib.load(stream)
    except (OSError, ValueError) as exc:
        raise ConfigurationError("Konfiguration nicht lesbar oder kein gültiges TOML.") from exc
    # Explicit, documented application variables only. Secrets are resolved separately.
    environment = {
        "NEWSCRAWLER_MODE": ("mode",),
        "NEWSCRAWLER_TIMEZONE": ("timezone",),
        "NEWSCRAWLER_DATA_DIR": ("storage", "data_dir"),
        "NEWSCRAWLER_PROFILE_FILE": ("profile", "file"),
        "NEWSCRAWLER_STRATA_BASE_URL": ("inference", "base_url"),
        "NEWSCRAWLER_STRATA_MODEL": ("inference", "model"),
    }
    for key, keys in environment.items():
        if key in os.environ:
            if len(keys) == 1:
                raw[keys[0]] = os.environ[key]
            else:
                section = raw.setdefault(keys[0], {})
                if isinstance(section, dict):
                    section[keys[1]] = os.environ[key]
    for key, value in (overrides or {}).items():
        override_keys = key.split(".")
        if len(override_keys) == 1:
            raw[key] = value
        else:
            section = raw.setdefault(override_keys[0], {})
            if isinstance(section, dict):
                section[override_keys[1]] = value
    try:
        return Settings.model_validate(raw)
    except ValidationError as exc:
        fields = sorted({".".join(map(str, error["loc"])) for error in exc.errors()})
        raise ConfigurationError("Ungültige Konfigurationsfelder: " + ", ".join(fields)) from exc
