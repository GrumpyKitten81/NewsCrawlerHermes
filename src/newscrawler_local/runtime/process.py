"""Bound the lifetime of an owned worker and reap it on stop or timeout."""

from __future__ import annotations

import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from threading import Event


@dataclass(frozen=True)
class ProcessResult:
    code: int
    stdout: str
    interrupted: bool = False


def run_command(
    command: list[str], timeout: float, grace: float, stop: Event | None = None
) -> ProcessResult:
    stop = stop or Event()
    started = time.monotonic()
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            command, stdout=output, stderr=None, start_new_session=os.name != "nt"
        )
        interrupted = False
        try:
            while process.poll() is None:
                if stop.wait(0.1) or time.monotonic() - started >= timeout:
                    interrupted = True
                    if os.name == "nt":
                        process.terminate()
                    else:
                        os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=grace)
                    except subprocess.TimeoutExpired:
                        if os.name == "nt":
                            process.kill()
                        else:
                            os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=10)
                    break
            process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
        output.seek(0)
        raw = output.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Worker output limit exceeded")
        return ProcessResult(process.returncode, raw.decode("utf-8"), interrupted)
