"""Read only an explicitly selected secret, never execute a dotenv file."""

import os
import shlex
from pathlib import Path

from newscrawler_local.models import AppError
from newscrawler_local.settings import Settings


def strata_key(settings: Settings, config: Path) -> str:
    value = os.environ.get(settings.inference.api_key_env, "").strip()
    if not value and settings.inference.api_key_file:
        path = settings.resolve(settings.inference.api_key_file, config)
        try:
            if path.stat().st_size > 65536:
                raise ValueError("Secret file too large")
            text = path.read_text(encoding="utf-8")
            variable = settings.inference.api_key_file_variable
            if variable:
                for line in text.splitlines():
                    line = line.strip().removeprefix("export ")
                    key, separator, raw = line.partition("=")
                    if separator and key.strip() == variable:
                        tokens = shlex.split(raw, comments=True, posix=True)
                        value = tokens[0] if len(tokens) == 1 else ""
                        break
            else:
                value = text.strip()
        except (OSError, ValueError) as exc:
            raise AppError(
                "Explizite API-Key-Datei nicht lesbar.", category="configuration", code=2
            ) from exc
    if not value or any(c in value for c in "\r\n\0"):
        if settings.inference.provider == "openrouter":
            raise AppError(
                "OpenRouter API-Key fehlt oder ist ungültig. "
                "NEWSCRAWLER_OPENROUTER_API_KEY oder explizite Schlüsseldatei konfigurieren.",
                category="authentication",
                code=2,
            )
        if not settings.inference.require_api_key:
            return ""
        raise AppError(
            "API-Key fehlt oder ist ungültig. Backends ohne Authentifizierung "
            "(z. B. Ollama, LM Studio) mit require_api_key = false konfigurieren.",
            category="authentication",
            code=2,
        )
    return value
