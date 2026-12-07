"""Local diagnostics; inference probes are always explicitly requested."""

from pathlib import Path

import httpx

from newscrawler_local.inference.schemas import ProbeResponse
from newscrawler_local.inference.secrets import strata_key
from newscrawler_local.inference.strata import StrataClient
from newscrawler_local.models import AppError, Record, utcnow
from newscrawler_local.pipeline import load_profile
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.deadline import Deadline
from newscrawler_local.settings import Settings
from newscrawler_local.sources.dispatcher import prepare


def doctor(
    settings: Settings,
    config: Path,
    *,
    inference: bool,
    transport: httpx.BaseTransport | None = None,
) -> tuple[Record, int]:
    checks: list[Record] = []
    code = 0
    enabled = [s for s in settings.sources if s.enabled]
    if not enabled:
        checks.append(
            {
                "check": "sources",
                "status": "warning",
                "message": "No sources activated; templates are available under source_templates/.",
            }
        )
    else:
        try:
            for source in enabled:
                prepare(source, settings.resolve(settings.plugins.directory, config))
            checks.append({"check": "sources", "status": "ok", "count": len(enabled)})
        except AppError as exc:
            checks.append({"check": "sources", "status": "error", "message": str(exc)})
            code = 2
    try:
        load_profile(settings, config)
        checks.append({"check": "profile", "status": "ok"})
    except AppError as exc:
        checks.append({"check": "profile", "status": "error", "message": str(exc)})
        code = 2
    data = settings.data_path(config)
    try:
        with Repository(data / "newscrawler.sqlite3", readonly=True) as repo:
            if not repo.integrity():
                raise AppError("SQLite integrity is faulty.", category="database", code=2)
            checks.append({"check": "database", "status": "ok"})
            service_state = repo.state("service", {})
            if settings.mode == "external" and service_state.get("state") == "running":
                checks.append(
                    {
                        "check": "scheduler",
                        "status": "warning",
                        "message": (
                            "Service state exists; check the active scheduler "
                            "before using external Cron."
                        ),
                    }
                )
    except AppError as exc:
        checks.append({"check": "database", "status": "error", "message": str(exc)})
        code = 2
    root = settings.inference.base_url.rsplit("/v1", 1)[0]
    base = settings.inference.base_url
    try:
        with httpx.Client(timeout=5, trust_env=False, transport=transport) as client:
            ready: Record | None = None
            try:
                if settings.inference.provider == "openrouter":
                    raise ValueError("Use OpenRouter model discovery")
                response = client.get(root + "/health")
                response.raise_for_status()
                health = response.json()
                if (
                    isinstance(health, dict)
                    and health.get("status") == "ok"
                    and health.get("loaded")
                ):
                    ready = {"model": health.get("model"), "loaded": True}
            except (httpx.HTTPError, ValueError, TypeError):
                pass
            if ready is None:
                # Generic OpenAI-compatible backends (Ollama, LM Studio) have no
                # /health contract; a reachable /models endpoint marks readiness.
                endpoint_probe = client.get(base + "/models")
                if endpoint_probe.status_code in {200, 401, 403}:
                    ready = {"model": None, "loaded": None}
            if ready is None:
                raise ValueError("inference endpoint not ready")
        checks.append(
            {
                "check": "inference_health",
                "provider": settings.inference.provider,
                "status": "ok",
                "model": ready.get("model"),
                "loaded": ready.get("loaded"),
            }
        )
    except (httpx.HTTPError, ValueError, TypeError):
        checks.append(
            {
                "check": "inference_health",
                "status": "error",
                "message": "Configured inference endpoint is unreachable.",
            }
        )
        code = code or 30
    if inference:
        client_strata: StrataClient | None = None
        try:
            client_strata = StrataClient(
                settings.inference,
                strata_key(settings, config),
                Deadline(settings.runtime.run_timeout_seconds),
                transport,
            )
            models = client_strata.models()
            if settings.inference.model not in models:
                raise AppError(
                    "Configured model is missing from the authenticated model list.",
                    category="configuration",
                    code=2,
                )
            probe = client_strata.request(
                'Return JSON {"ok":true}.', {"task": "connectivity probe"}, ProbeResponse
            )
            if not probe.ok:
                raise AppError(
                    "Inference test not confirmed.", category="inference_response", code=30
                )
            checks.append(
                {
                    "check": "inference",
                    "status": "ok",
                    "model": settings.inference.model,
                    "output_mode": settings.inference.output_mode,
                    "scope": "locally_validated_response_not_proof_of_server_schema_enforcement",
                }
            )
        except AppError as exc:
            checks.append(
                {
                    "check": "inference",
                    "status": "error",
                    "message": str(exc),
                    "category": exc.category,
                }
            )
            code = exc.code
        finally:
            if client_strata:
                client_strata.close()
    return {
        "status": "failed" if code else "succeeded",
        "checked_at": utcnow(),
        "checks": checks,
    }, code
