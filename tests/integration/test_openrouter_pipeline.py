import httpx

from newscrawler_local.pipeline import run_pipeline
from newscrawler_local.runtime.health import doctor
from newscrawler_local.settings import InferenceSettings


def cloud_settings(**changes):
    data = dict(
        provider="openrouter",
        allow_cloud=True,
        base_url="https://openrouter.ai/api/v1",
        model="test/model",
        max_retries=0,
    )
    return InferenceSettings.model_validate({**data, **changes})


def test_switch_to_cloud_and_between_models_invalidates_pending_cache(app, server, monkeypatch):
    settings, config = app
    monkeypatch.setenv("NEWSCRAWLER_OPENROUTER_API_KEY", "synthetic-key")
    first = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert first.counts.selected == 1
    settings.inference = cloud_settings()
    second = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert second.code == 0 and second.counts.evaluated == 1 and second.newsletter is None
    repeated = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert repeated.counts.evaluated == 0
    settings.inference = cloud_settings(model="test/changed-model")
    third = run_pipeline(settings, config, transport=httpx.MockTransport(server))
    assert third.counts.evaluated == 1 and third.newsletter is None


def test_cloud_failure_is_resumable_and_never_uses_local_backend(app, server, monkeypatch):
    settings, config = app
    settings.inference = cloud_settings()
    monkeypatch.setenv("NEWSCRAWLER_OPENROUTER_API_KEY", "synthetic-key")
    hosts = []

    def handler(request):
        hosts.append(request.url.host)
        return server(request)

    server.inference_error = True
    first = run_pipeline(settings, config, transport=httpx.MockTransport(handler))
    assert first.code == 30
    server.inference_error = False
    resumed = run_pipeline(
        settings,
        config,
        resume_id=first.run_id,
        fetch_sources=False,
        transport=httpx.MockTransport(handler),
    )
    assert resumed.code == 0 and resumed.counts.selected == 1
    assert set(hosts) == {"news.test", "openrouter.ai"}


def test_cloud_doctor_uses_models_not_local_health(app, server, monkeypatch):
    settings, config = app
    settings.inference = cloud_settings()
    monkeypatch.setenv("NEWSCRAWLER_OPENROUTER_API_KEY", "synthetic-key")
    seen = []

    def handler(request):
        seen.append(str(request.url))
        assert request.url.host == "openrouter.ai"
        if request.url.path == "/api/v1/models":
            return httpx.Response(200, json={"data": [{"id": "test/model"}]})
        return server(request)

    report, code = doctor(settings, config, inference=True, transport=httpx.MockTransport(handler))
    assert code == 0 and all(c["status"] == "ok" for c in report["checks"])
    assert not any("/health" in url for url in seen)
