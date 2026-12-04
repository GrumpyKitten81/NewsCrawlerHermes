"""Versioned TOML settings. Loading does not contact services or load secrets."""

import re
import tomllib
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

PositiveInt = Annotated[int, Field(gt=0)]
OutputFormat = Literal["html", "markdown", "json"]


def default_output_formats() -> list[OutputFormat]:
    return ["html", "markdown", "json"]


class ConfigurationError(ValueError):
    """Safe user-facing error without raw settings values or credentials."""


class SettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)


class InferenceSettings(SettingsModel):
    base_url: str = "http://127.0.0.1:8080/v1"
    model: Annotated[str, Field(min_length=1)] = "qwen3.8-flash-next-iq3_s"
    api_key_env: str = "NEWSCRAWLER_STRATA_API_KEY"
    output_mode: Literal["validated_json", "json_schema"] = "validated_json"
    connect_timeout_seconds: PositiveInt = 5
    read_timeout_seconds: PositiveInt = 180
    max_retries: Annotated[int, Field(ge=0, le=5)] = 2
    max_batch_articles: PositiveInt = 20
    max_parallel_requests: Literal[1] = 1

    @field_validator("base_url")
    @classmethod
    def local_endpoint(cls, value: str) -> str:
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
        return value.rstrip("/")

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
    retention_months: PositiveInt = 6
    identity_retention_months: PositiveInt = 12


class OutputSettings(SettingsModel):
    formats: list[OutputFormat] = Field(default_factory=default_output_formats)
    include_rejected: bool = False

    @field_validator("formats")
    @classmethod
    def unique_formats(cls, values: list[OutputFormat]) -> list[OutputFormat]:
        if not values or len(values) != len(set(values)):
            raise ValueError("output formats must be nonempty and unique")
        return values


class SMTPSettings(SettingsModel):
    # Enabling delivery requires the P4 implementation and a complete secret/TLS contract.
    enabled: Literal[False] = False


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

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("unknown IANA timezone") from exc
        return value

    def profile_path(self, config_path: Path) -> Path:
        path = Path(self.profile.file).expanduser()
        if not path.is_absolute():
            path = config_path.resolve().parent / path
        return path.resolve()


def load_settings(path: Path) -> Settings:
    """Load exactly the specified file; never search other projects or load .env."""
    try:
        with path.open("rb") as stream:
            raw = tomllib.load(stream)
    except (OSError, ValueError) as exc:
        raise ConfigurationError("Konfiguration nicht lesbar oder kein gültiges TOML.") from exc
    try:
        return Settings.model_validate(raw)
    except ValidationError as exc:
        fields = sorted({".".join(map(str, error["loc"])) for error in exc.errors()})
        raise ConfigurationError("Ungültige Konfigurationsfelder: " + ", ".join(fields)) from exc
