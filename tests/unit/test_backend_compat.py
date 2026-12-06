"""Offline contract tests for OpenAI-compatible local backends (Ollama, LM Studio)."""

import httpx
import pytest

from newscrawler_local.inference.schemas import ProbeResponse
from newscrawler_local.inference.secrets import strata_key
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import InferenceSettings, Settings


def test_keyless_backend_sends_no_authorization_header(tmp_path, monkeypatch):
    monkeypatch.delenv("NEWSCRAWLER_STRATA_API_KEY", raising=False)
    settings = Settings(inference=InferenceSettings(require_api_key=False))
    key = strata_key(settings, tmp_path / "config.toml")
    assert key == ""

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]},
        )

    client = StrataClient(settings.inference, key, Deadline(30), httpx.MockTransport(handler))
    try:
        assert client.request("JSON please", {}, ProbeResponse).ok is True
    finally:
        client.close()
    assert "authorization" not in seen[0].headers


def test_missing_key_error_names_opt_out(tmp_path, monkeypatch):
    monkeypatch.delenv("NEWSCRAWLER_STRATA_API_KEY", raising=False)
    settings = Settings()
    with pytest.raises(AppError) as error:
        strata_key(settings, tmp_path / "config.toml")
    assert error.value.code == 2
    assert "require_api_key" in str(error.value)


def test_unsupported_response_format_gets_actionable_hint():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400, json={"error": {"message": "field response_format is not supported"}}
        )

    client = StrataClient(
        InferenceSettings(max_retries=0, output_mode="json_schema"),
        "test-key",
        Deadline(30),
        httpx.MockTransport(handler),
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    message = str(error.value)
    assert error.value.code == 2 and "output_mode" in message


def test_unsupported_reasoning_effort_gets_actionable_hint():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, text="unknown parameter: reasoning_effort")

    client = StrataClient(
        InferenceSettings(max_retries=0, reasoning_effort="low"),
        "test-key",
        Deadline(30),
        httpx.MockTransport(handler),
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    message = str(error.value)
    assert error.value.code == 2 and "reasoning_effort entfernen" in message


def test_ollama_style_model_list_is_accepted():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/models"
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "qwen3:8b", "object": "model"},
                    {"id": "llama3.2", "object": "model"},
                ]
            },
        )

    client = StrataClient(
        InferenceSettings(base_url="http://localhost:11434/v1"),
        "",
        Deadline(30),
        httpx.MockTransport(handler),
    )
    try:
        assert client.models() == ["qwen3:8b", "llama3.2"]
    finally:
        client.close()


def test_truncated_output_gets_one_correction_then_fails():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "length", "message": {"content": '{"ok":'}}]},
        )

    client = StrataClient(
        InferenceSettings(max_retries=0), "test-key", Deadline(30), httpx.MockTransport(handler)
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.code == 30 and len(calls) == 2


def test_empty_content_accepts_only_full_reasoning_json():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        reasoning = '{"ok": true}' if len(calls) == 1 else 'thinking... {"ok": true} trailing prose'
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": "", "reasoning_content": reasoning},
                    }
                ]
            },
        )

    client = StrataClient(
        InferenceSettings(max_retries=0), "test-key", Deadline(30), httpx.MockTransport(handler)
    )
    try:
        assert client.request("JSON please", {}, ProbeResponse).ok is True
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.code == 30 and len(calls) == 3
