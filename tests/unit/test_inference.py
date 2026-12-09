import json

import httpx
import pytest

from newscrawler_local.inference.schemas import ProbeResponse
from newscrawler_local.inference.secrets import strata_key
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import InferenceSettings, Settings


@pytest.mark.parametrize("content", ['{"ok":"true"}', '{"ok":true,"extra":1}', "not json"])
def test_invalid_structured_answers_are_retried_only_once(content):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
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


def test_authentication_error_is_not_retried_or_echoed():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(401, json={"error": "secret-test-value"})

    client = StrataClient(
        InferenceSettings(), "test-key", Deadline(30), httpx.MockTransport(handler)
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.code == 2 and len(calls) == 1
    assert "secret-test-value" not in str(error.value)


def test_explicit_dotenv_file_reads_only_selected_variable(tmp_path, monkeypatch):
    monkeypatch.delenv("NEWSCRAWLER_STRATA_API_KEY", raising=False)
    config = tmp_path / "config.toml"
    secret = tmp_path / "hermes.env"
    secret.write_text(
        'OPENROUTER_API_KEY=unrelated\nSTRATA_API_KEY="local-test-key" # comment\nCOMMA'
        "ND=$(touch forbidden)\n"
    )
    settings = Settings.model_validate(
        {"inference": {"api_key_file": "hermes.env", "api_key_file_variable": "STRATA_API_KEY"}}
    )
    assert strata_key(settings, config) == "local-test-key"
    monkeypatch.setenv("NEWSCRAWLER_STRATA_API_KEY", "override")
    assert strata_key(settings, config) == "override"
    assert not (tmp_path / "forbidden").exists()


def test_truncated_response_cannot_pass_even_when_partial_json_is_valid():
    def handler(request):
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "length", "message": {"content": '{"ok":true}'}}]},
        )

    client = StrataClient(
        InferenceSettings(max_retries=0), "test-key", Deadline(30), httpx.MockTransport(handler)
    )
    try:
        with pytest.raises(AppError) as error:
            client.request("JSON please", {}, ProbeResponse)
    finally:
        client.close()
    assert error.value.code == 30


def test_doctor_checks_real_contract_offline(app, server, monkeypatch):
    from newscrawler_local.runtime.health import doctor

    settings, config = app
    report, code = doctor(settings, config, inference=True, transport=httpx.MockTransport(server))
    assert code == 0 and all(check["status"] == "ok" for check in report["checks"])
    monkeypatch.delenv("NEWSCRAWLER_STRATA_API_KEY")
    report, code = doctor(settings, config, inference=True, transport=httpx.MockTransport(server))
    assert code == 2 and report["checks"][-1]["category"] == "authentication"


def test_multistage_refinement_still_runs_global_source_limit(app, server):
    from newscrawler_local.refinement import refine

    settings, _config = app
    settings.inference.max_input_chars = 1700
    rows = [
        {
            "article_id": str(i),
            "source_id": "test",
            "snapshot_json": json.dumps(
                {"title": f"Robot {i}", "content": "Robotics news " * 8, "lang": "en"}
            ),
        }
        for i in range(12)
    ]
    client = StrataClient(settings.inference, "test-key", Deadline(30), httpx.MockTransport(server))
    try:
        kept, outcomes = refine(client, rows, "Reader likes robotics and software.", 3)
        seen = {o["article_id"] for o in outcomes} | set(kept)
        assert seen == {str(i) for i in range(12)}
    finally:
        client.close()
    assert len(kept) == 3 and len(server.calls) > 1
