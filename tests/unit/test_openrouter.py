import json

import httpx
import pytest
from pydantic import ValidationError

from newscrawler_local.inference.schemas import ProbeResponse
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import InferenceSettings


def cloud(**changes):
    return InferenceSettings.model_validate(
        dict(
            provider="openrouter",
            allow_cloud=True,
            base_url="https://openrouter.ai/api/v1",
            model="test/model",
            **changes,
        )
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"allow_cloud": False},
        {"provider": "local"},
        {"base_url": "http://openrouter.ai/api/v1"},
        {"base_url": "https://openrouter.ai.evil.test/api/v1"},
        {"base_url": "https://secret@openrouter.ai/api/v1"},
        {"base_url": "https://openrouter.ai/api/v1?key=x"},
        {"require_api_key": False},
        {"model": "openrouter/auto"},
        {"model": "local-model"},
    ],
)
def test_cloud_optin_and_destination_required(changes):
    data = cloud().model_dump()
    with pytest.raises(ValidationError):
        InferenceSettings.model_validate({**data, **changes})


@pytest.mark.parametrize("mode", ["validated_json", "json_schema"])
def test_cloud_request_preserves_contract_and_disables_routing_fallbacks(mode):
    seen = []

    def handler(request):
        seen.append(request)
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer synthetic-key"
        body = json.loads(request.content)
        assert body["model"] == "test/model"
        assert body["provider"] == dict(
            require_parameters=True, allow_fallbacks=False, data_collection="deny"
        )
        assert body["response_format"]["type"] == (
            "json_schema" if mode == "json_schema" else "json_object"
        )
        assert body["reasoning"] == {"effort": "low"}
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]},
        )

    client = StrataClient(
        cloud(output_mode=mode, reasoning_effort="low"),
        "synthetic-key",
        Deadline(30),
        httpx.MockTransport(handler),
    )
    try:
        assert client.request("Return JSON", {}, ProbeResponse).ok
    finally:
        client.close()
    assert len(seen) == 1
    assert client.settings.api_key_env == "NEWSCRAWLER_OPENROUTER_API_KEY"


@pytest.mark.parametrize(
    "status,category",
    [
        (401, "authentication"),
        (402, "inference_credits"),
        (404, "inference_configuration"),
        (302, "inference_configuration"),
    ],
)
def test_cloud_errors_are_sanitized_without_fallback(status, category):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            status, headers={"Location": "https://other.test"}, text="PRIVATE_PROMPT_AND_KEY"
        )

    client = StrataClient(cloud(), "synthetic-key", Deadline(30), httpx.MockTransport(handler))
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.category == category and error.value.code == 2
    assert "PRIVATE_PROMPT_AND_KEY" not in str(error.value)
    assert len(requests) == 1


def test_cloud_200_error_is_not_a_valid_answer():
    client = StrataClient(
        cloud(),
        "synthetic-key",
        Deadline(30),
        httpx.MockTransport(
            lambda r: httpx.Response(200, json={"error": {"message": "PRIVATE_DETAIL"}})
        ),
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.category == "inference_provider" and "PRIVATE_DETAIL" not in str(error.value)


def test_cloud_cannot_use_an_empty_key_or_bypass_consent():
    with pytest.raises(AppError):
        StrataClient(cloud(), "", Deadline(30))
    with pytest.raises(ValidationError):
        StrataClient(cloud().model_copy(update={"allow_cloud": False}), "key", Deadline(30))


def test_cloud_uses_only_selected_key_source(tmp_path, monkeypatch):
    from newscrawler_local.inference.secrets import strata_key
    from newscrawler_local.settings import Settings

    monkeypatch.delenv("NEWSCRAWLER_OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("NEWSCRAWLER_STRATA_API_KEY", "local-key-must-not-leak")
    settings = Settings(inference=cloud())
    with pytest.raises(AppError) as error:
        strata_key(settings, tmp_path / "config.toml")
    assert "require_api_key = false" not in str(error.value)
    path = tmp_path / "hermes.env"
    path.write_text('STRATA_API_KEY=unrelated\nOPENROUTER_API_KEY="synthetic-cloud-key"\n')
    settings.inference = cloud(api_key_file=str(path), api_key_file_variable="OPENROUTER_API_KEY")
    assert strata_key(settings, tmp_path / "config.toml") == "synthetic-cloud-key"
