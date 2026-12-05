"""OS-backed nonblocking locks; all mutations use the same processing lock."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import portalocker

from newscrawler_local.models import AppError


@contextmanager
def exclusive(data_dir: Path, name: str = "processing") -> Iterator[None]:
    data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = portalocker.Lock(data_dir / f"{name}.lock", mode="a", timeout=0)
    try:
        lock.acquire()
    except portalocker.exceptions.LockException as exc:
        raise AppError(
            "Eine andere Instanz verarbeitet dieses Datenverzeichnis.", category="busy", code=20
        ) from exc
    try:
        yield
    finally:
        lock.release()
