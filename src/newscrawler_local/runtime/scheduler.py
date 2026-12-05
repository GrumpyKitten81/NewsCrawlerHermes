"""Persistent daily slots, latest-only catch-up and cooperative signal handling."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from zoneinfo import ZoneInfo

from newscrawler_local.models import AppError, fingerprint, utcnow
from newscrawler_local.repository import Repository
from newscrawler_local.runtime.locking import exclusive
from newscrawler_local.runtime.process import run_command
from newscrawler_local.settings import Settings


def latest_slot(now: datetime, since: datetime, times: list[str], timezone: str) -> datetime | None:
    zone = ZoneInfo(timezone)
    local = now.astimezone(zone)
    candidates = []
    # Only the most recent missed slot matters, even after long downtime.
    for days in range(3):
        date = (local - timedelta(days=days)).date()
        for time in times:
            hour, minute = map(int, time.split(":"))
            value = datetime(date.year, date.month, date.day, hour, minute, tzinfo=zone, fold=0)
            utc = value.astimezone(UTC)
            # Skip nonexistent local times; ambiguous time executes only its first occurrence.
            if utc.astimezone(zone).replace(tzinfo=None) != value.replace(tzinfo=None):
                continue
            if since < utc <= now:
                candidates.append(utc)
    return max(candidates) if candidates else None


def service(settings: Settings, config: Path, stop: Event | None = None) -> None:
    if settings.mode != "service":
        raise AppError(
            "serve benötigt mode=service; externen Scheduler vorher pausieren.",
            category="configuration",
            code=2,
        )
    if not any(source.enabled for source in settings.sources):
        raise AppError(
            "Keine Quellen aktiviert. Quellen in config.toml ergänzen.",
            category="configuration",
            code=2,
        )
    stop = stop or Event()
    data = settings.data_path(config)
    previous_handlers = {}
    owned = False

    def request_stop(signum: int, frame: object) -> None:
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.signal(sig, request_stop)
    try:
        with exclusive(data, "service"):
            owned = True
            with exclusive(data), Repository(data / "newscrawler.sqlite3") as repo:
                state = repo.state("scheduler", {})
                cursor = (
                    datetime.fromisoformat(state["cursor"])
                    if state.get("cursor")
                    else datetime.now(UTC)
                )
                repo.set_state("scheduler", {"cursor": cursor.isoformat()})
            first = True
            while not stop.is_set():
                now = datetime.now(UTC)
                slot = latest_slot(now, cursor, settings.schedule.daily_times, settings.timezone)
                request_id = "slot:" + fingerprint([str(data), slot.isoformat()]) if slot else None
                if slot or (first and settings.schedule.run_on_start):
                    try:
                        command = (
                            [sys.executable]
                            if getattr(sys, "frozen", False)
                            else [sys.executable, "-m", "newscrawler_local"]
                        )
                        command += [
                            "--config",
                            str(config),
                            "--data-dir",
                            str(data),
                            "--profile-file",
                            str(settings.profile_path(config)),
                            "--model",
                            settings.inference.model,
                            "--strata-url",
                            settings.inference.base_url,
                            "run",
                            "--once",
                            "--json",
                        ]
                        if request_id:
                            command += ["--request-id", request_id]
                        result = run_command(
                            command,
                            settings.runtime.run_timeout_seconds + 5,
                            settings.runtime.stop_grace_seconds,
                            stop,
                        )
                        payload = json.loads(result.stdout) if result.stdout else {}
                        # A returned skip is an already admitted slot. Lock contention is retried.
                        if result.code != 20 or payload.get("status") == "skipped":
                            cursor = now
                        logging.info(
                            "service run=%s status=%s code=%s",
                            payload.get("run_id"),
                            payload.get("status"),
                            result.code,
                        )
                    except AppError as exc:
                        if exc.code != 20:
                            raise
                else:
                    cursor = now
                first = False
                try:
                    with exclusive(data), Repository(data / "newscrawler.sqlite3") as repo:
                        repo.set_state("scheduler", {"cursor": cursor.isoformat()})
                        repo.set_state(
                            "service",
                            {"state": "running", "pid": os.getpid(), "heartbeat": utcnow()},
                        )
                except AppError as exc:
                    if exc.code != 20:
                        raise
                stop.wait(10)
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
        try:
            if owned:
                with exclusive(data), Repository(data / "newscrawler.sqlite3") as repo:
                    repo.recover()
                    repo.set_state(
                        "service", {"state": "stopped", "pid": os.getpid(), "heartbeat": utcnow()}
                    )
        except (AppError, OSError):
            pass
