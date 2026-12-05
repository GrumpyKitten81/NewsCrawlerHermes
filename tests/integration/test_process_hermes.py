import importlib.util
import json
import subprocess
import sys
import threading
import time
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from newscrawler_local.runtime.process import run_command

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]


def wrapper():
    spec = importlib.util.spec_from_file_location(
        "newscrawler_job", ROOT / "integrations/hermes/newscrawler_job.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_owned_worker_is_terminated_and_reaped_on_timeout(tmp_path):
    code = "import time; time.sleep(60)"
    started = time.monotonic()
    result = run_command([sys.executable, "-c", code], timeout=0.2, grace=0.2)
    assert result.interrupted and result.code != 0 and time.monotonic() - started < 5


def test_owned_worker_is_terminated_on_service_stop():
    stop = threading.Event()
    timer = threading.Timer(0.2, stop.set)
    timer.start()
    try:
        result = run_command(
            [sys.executable, "-c", "import time; time.sleep(60)"], timeout=60, grace=0.2, stop=stop
        )
        assert result.interrupted and result.code != 0
    finally:
        timer.join()


def test_hermes_suppresses_empty_success_and_normalizes_busy(capsys):
    module = wrapper()
    assert module.report(0, {"status": "succeeded", "newsletter": None}) == 0
    assert module.report(20, {"status": "skipped"}) == 0
    assert capsys.readouterr().out == ""
    assert (
        module.report(
            30,
            {
                "status": "failed",
                "run_id": "r",
                "errors": [
                    {"category": "inference_response", "message": "DO NOT FORWARD RAW DETAIL"}
                ],
            },
        )
        == 30
    )
    assert "DO NOT FORWARD" not in capsys.readouterr().out


def test_generated_services_quote_paths_and_are_valid_xml(tmp_path):
    import plistlib
    import xml.etree.ElementTree as ET

    spec = importlib.util.spec_from_file_location(
        "render_service", ROOT / "scripts/render_service.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    app = PurePosixPath("/opt/Application with spaces/crawler")
    cfg = PurePosixPath("/var/lib/Settings with spaces/config.toml")
    _, systemd = module.generate("linux", app, cfg, tmp_path)
    assert f'"{app}"' in systemd.decode()
    _, mac = module.generate("macos", app, cfg, tmp_path)
    assert plistlib.loads(mac)["ProgramArguments"] == [str(app), "--config", str(cfg), "serve"]
    win_app = PureWindowsPath("C:/Application with spaces/crawler.exe")
    win_config = PureWindowsPath("C:/Settings with spaces/config.toml")
    _, windows = module.generate("windows", win_app, win_config, tmp_path)
    assert ET.fromstring(windows).find("executable").text == str(win_app)


def test_hermes_executes_real_cli_and_validates_failure_contract(tmp_path):
    import os

    module = wrapper()
    app = Path(sys.executable).parent / (
        "newscrawler-local.exe" if os.name == "nt" else "newscrawler-local"
    )
    code, payload = module.execute(app, tmp_path / "missing.toml", timeout=10, grace=1)
    assert code == 2 and payload["errors"][0]["category"] == "configuration"


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="POSIX signals; Windows service stop is a target-system acceptance",
)
def test_service_lock_and_graceful_stop_are_real_processes(app):

    settings, config = app
    config.write_text(
        'mode = "service"\n[storage]\ndata_dir = '
        + repr(str(settings.data_path(config)))
        + '\n[[sources]]\nid="test"\nname="Test"\nurl="https://example.test/feed"\n'
    )
    command = [
        sys.executable,
        "-m",
        "newscrawler_local",
        "--config",
        str(config),
        "serve",
        "--json",
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    from newscrawler_local.repository import Repository

    try:
        until = time.monotonic() + 10
        while time.monotonic() < until:
            with Repository(
                settings.data_path(config) / "newscrawler.sqlite3", readonly=True
            ) as repo:
                state = repo.state("service", {})
            if state.get("state") == "running":
                break
            time.sleep(0.05)
        assert state["state"] == "running"
        duplicate = subprocess.run(command, capture_output=True, text=True, timeout=10)
        assert duplicate.returncode == 20
        with Repository(settings.data_path(config) / "newscrawler.sqlite3", readonly=True) as repo:
            assert repo.state("service")["state"] == "running"
        process.terminate()
        stdout, _stderr = process.communicate(timeout=10)
        assert process.returncode == 0 and json.loads(stdout)["status"] == "stopped"
        with Repository(settings.data_path(config) / "newscrawler.sqlite3", readonly=True) as repo:
            assert repo.state("service")["state"] == "stopped"
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=10)
