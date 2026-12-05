"""One monotonic deadline and cooperative cancellation for an entire run."""

import time
from threading import Event

from newscrawler_local.models import AppError


class Deadline:
    def __init__(self, seconds: float, stop: Event | None = None):
        self.end = time.monotonic() + seconds
        self.stop = stop or Event()

    def remaining(self) -> float:
        if self.stop.is_set():
            raise AppError("Verarbeitung kontrolliert unterbrochen.", category="interrupted")
        remaining = self.end - time.monotonic()
        if remaining <= 0:
            raise AppError(
                "Gesamtzeitlimit erreicht; offene Arbeit bleibt erhalten.", category="deadline"
            )
        return remaining

    def wait(self, seconds: float) -> None:
        self.stop.wait(min(seconds, self.remaining()))
        self.remaining()
