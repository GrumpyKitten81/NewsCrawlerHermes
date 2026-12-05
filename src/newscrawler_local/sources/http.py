"""Bounded HTTP transport shared by the explicitly configured sources."""

import httpx

from newscrawler_local.models import AppError
from newscrawler_local.runtime.deadline import Deadline


def fetch(
    client: httpx.Client,
    url: str,
    headers: dict[str, str],
    deadline: Deadline,
    max_bytes: int,
    timeout: int,
) -> tuple[bytes | None, dict[str, str]]:
    try:
        with client.stream(
            "GET", url, headers=headers, timeout=min(timeout, deadline.remaining())
        ) as response:
            if response.status_code == 304:
                return None, {**dict(response.headers), "_response_url": str(response.url)}
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                deadline.remaining()
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise AppError("Quelle überschreitet das Größenlimit.", category="source_size")
            return bytes(body), {**dict(response.headers), "_response_url": str(response.url)}
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        retryable = status == 429 or status >= 500
        raise AppError(
            f"Nachrichtenquelle antwortet mit HTTP {status}.",
            category="source_http_retryable" if retryable else "source_http",
        ) from exc
    except httpx.HTTPError as exc:
        raise AppError(
            "Nachrichtenquelle nicht erreichbar oder HTTP-Fehler.", category="source_http_retryable"
        ) from exc
