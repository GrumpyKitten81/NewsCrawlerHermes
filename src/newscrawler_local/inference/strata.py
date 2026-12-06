"""Explicit local/OpenRouter Chat Completions adapter with bounded retries and validation."""

from __future__ import annotations

import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from newscrawler_local.models import AppError, Record
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import InferenceSettings

T = TypeVar("T", bound=BaseModel)


class StrataClient:
    def __init__(
        self,
        settings: InferenceSettings,
        key: str,
        deadline: Deadline,
        transport: httpx.BaseTransport | None = None,
    ):
        settings = InferenceSettings.model_validate(settings.model_dump())
        if settings.provider == "openrouter" and not key.strip():
            raise AppError("OpenRouter API-Key fehlt.", category="authentication", code=2)
        self.settings = settings
        self.deadline = deadline
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        self.client = httpx.Client(
            base_url=settings.base_url.rstrip("/") + "/",
            headers=headers,
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self.client.close()

    def _json(self, method: str, path: str, body: Record | None = None) -> Record:
        for attempt in range(self.settings.max_retries + 1):
            remaining = self.deadline.remaining()
            timeout = httpx.Timeout(
                min(self.settings.read_timeout_seconds, remaining),
                connect=min(self.settings.connect_timeout_seconds, remaining),
            )
            try:
                with self.client.stream(method, path, json=body, timeout=timeout) as response:
                    if response.status_code in {401, 403}:
                        raise AppError(
                            "Authentifizierung am Inferenz-Endpunkt fehlgeschlagen.",
                            category="authentication",
                            code=2,
                        )
                    if response.status_code == 402:
                        raise AppError(
                            "OpenRouter-Guthaben oder Ausgabenlimit prüfen (HTTP 402).",
                            category="inference_credits",
                            code=2,
                        )
                    if response.status_code in {408, 429} or response.status_code >= 500:
                        raise httpx.HTTPStatusError(
                            "Temporary inference backend failure",
                            request=response.request,
                            response=response,
                        )
                    if response.status_code in {400, 422}:
                        # Backends can echo prompts, credentials or article text in
                        # errors. Inspect only a bounded prefix for known hints;
                        # never include the raw response in ordinary error output.
                        detail_bytes = bytearray()
                        for chunk in response.iter_bytes(chunk_size=4096):
                            self.deadline.remaining()
                            detail_bytes.extend(chunk[: 4096 - len(detail_bytes)])
                            if len(detail_bytes) >= 4096:
                                break
                        detail = detail_bytes.decode("utf-8", "replace").lower()
                        hints: list[str] = []
                        if "response_format" in detail:
                            hints.append(
                                'output_mode = "validated_json" pruefen; '
                                "json_schema wird vom Backend moeglicherweise "
                                "nicht unterstuetzt"
                            )
                        if "reasoning_effort" in detail:
                            hints.append(
                                "reasoning_effort entfernen; das Backend lehnt den Parameter ab"
                            )
                        hint = (" Hinweise: " + "; ".join(hints)) if hints else ""
                        raise AppError(
                            f"Inferenz-Endpunkt lehnt die Anfrage ab (HTTP "
                            f"{response.status_code}).{hint}",
                            category="inference_configuration",
                            code=2,
                        )
                    if response.status_code >= 300:
                        raise AppError(
                            f"Inferenz-Endpunkt lehnt die Anfrage ab "
                            f"(HTTP {response.status_code}).",
                            category="inference_configuration",
                            code=2,
                        )
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        self.deadline.remaining()
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            raise AppError(
                                "Inferenz-Antwort überschreitet das Limit.",
                                category="inference_response",
                                code=30,
                            )
                parsed = json.loads(data)
                if not isinstance(parsed, dict):
                    raise ValueError("Not an object")
                if "error" in parsed:
                    raise AppError(
                        "Inferenz-Anbieter meldet einen Fehler; offene Arbeit bleibt erhalten.",
                        category="inference_provider",
                        code=30,
                    )
                return parsed
            except (httpx.HTTPError, ValueError) as exc:
                if attempt == self.settings.max_retries:
                    raise AppError(
                        "Inferenz-Endpunkt nicht erreichbar oder keine gültige API-Antwort.",
                        category="inference_transport",
                        code=30,
                    ) from exc
                self.deadline.wait(min(2**attempt, 8))
        raise AssertionError("Unreachable")

    def models(self) -> list[str]:
        response = self._json("GET", "models")
        try:
            return [str(item["id"]) for item in response["data"]]
        except (KeyError, TypeError) as exc:
            raise AppError(
                "Ungültige Modellliste vom Inferenz-Endpunkt.",
                category="inference_response",
                code=30,
            ) from exc

    def request(self, system: str, payload: Record, schema: type[T]) -> T:
        text = json.dumps(payload, ensure_ascii=False)
        if len(system) + len(text) > self.settings.max_input_chars:
            raise AppError(
                "Inferenz-Eingabebudget überschritten.", category="inference_budget", code=30
            )
        response_format: Record = {"type": "json_object"}
        if self.settings.output_mode == "json_schema":
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": schema.model_json_schema(),
                },
            }
        body: Record = {
            "model": self.settings.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
            "response_format": response_format,
            "max_tokens": self.settings.max_output_tokens,
        }
        if self.settings.provider == "openrouter":
            body["provider"] = {
                "require_parameters": True,
                "allow_fallbacks": False,
                "data_collection": "deny",
            }
        if self.settings.reasoning_effort is not None:
            if self.settings.provider == "openrouter":
                body["reasoning"] = {"effort": self.settings.reasoning_effort}
            else:
                body["reasoning_effort"] = self.settings.reasoning_effort
        # Exactly one controlled correction for malformed/truncated structured output.
        for correction in range(2):
            response = self._json("POST", "chat/completions", body)
            try:
                choice = response["choices"][0]
                if choice.get("finish_reason") not in {None, "stop"}:
                    raise ValueError("Incomplete output")
                message = choice["message"]
                content = str(message.get("content") or "")
                if not content.strip() and isinstance(message.get("reasoning_content"), str):
                    # Some backends (e.g. LM Studio with reasoning chat
                    # templates) route the whole generation into
                    # reasoning_content. Accept it only when the entire field
                    # validates against the schema, never partial prose.
                    content = message["reasoning_content"]
                return schema.model_validate_json(content)
            except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
                if correction:
                    raise AppError(
                        "Inferenz-Endpunkt liefert keine vertragskonforme vollständige "
                        "JSON-Antwort.",
                        category="inference_response",
                        code=30,
                    ) from exc
                body["messages"][0]["content"] = system + (
                    " Return ONLY a complete JSON object matching the requested schem"
                    "a. No markdown or extra fields."
                )
        raise AssertionError("Unreachable")
