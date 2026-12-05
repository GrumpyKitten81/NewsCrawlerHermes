"""Explicit local Chat Completions adapter with bounded retries and validation."""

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
        self.settings = settings
        self.deadline = deadline
        self.client = httpx.Client(
            base_url=settings.base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {key}"},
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
                            "Strata-Authentifizierung fehlgeschlagen.",
                            category="authentication",
                            code=2,
                        )
                    if response.status_code == 429 or response.status_code >= 500:
                        raise httpx.HTTPStatusError(
                            "Temporary Strata failure", request=response.request, response=response
                        )
                    if response.status_code >= 300:
                        raise AppError(
                            f"Strata lehnt die Anfrage ab (HTTP {response.status_code}).",
                            category="inference_configuration",
                            code=2,
                        )
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        self.deadline.remaining()
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            raise AppError(
                                "Strata-Antwort überschreitet das Limit.",
                                category="inference_response",
                                code=30,
                            )
                parsed = json.loads(data)
                if not isinstance(parsed, dict):
                    raise ValueError("Not an object")
                return parsed
            except (httpx.HTTPError, ValueError) as exc:
                if attempt == self.settings.max_retries:
                    raise AppError(
                        "Strata nicht erreichbar oder keine gültige API-Antwort.",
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
                "Ungültige Modellliste von Strata.", category="inference_response", code=30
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
        if self.settings.reasoning_effort is not None:
            body["reasoning_effort"] = self.settings.reasoning_effort
        # Exactly one controlled correction for malformed/truncated structured output.
        for correction in range(2):
            response = self._json("POST", "chat/completions", body)
            try:
                choice = response["choices"][0]
                if choice.get("finish_reason") not in {None, "stop"}:
                    raise ValueError("Incomplete output")
                return schema.model_validate_json(choice["message"]["content"])
            except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
                if correction:
                    raise AppError(
                        "Strata liefert keine vertragskonforme vollständige JSON-Antwort.",
                        category="inference_response",
                        code=30,
                    ) from exc
                body["messages"][0]["content"] = system + (
                    " Return ONLY a complete JSON object matching the requested schem"
                    "a. No markdown or extra fields."
                )
        raise AssertionError("Unreachable")
