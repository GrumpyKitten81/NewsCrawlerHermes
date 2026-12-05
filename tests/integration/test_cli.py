import json
import subprocess
import sys
from pathlib import Path

import pytest

from newscrawler_local import __version__
from newscrawler_local.cli import main

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


def invoke(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "newscrawler_local", *args],
        cwd=tmp_path,
        capture_output=True,
        encoding="utf-8",
        timeout=15,
        check=False,
    )


def test_module_entrypoint_outside_checkout(tmp_path: Path):
    result = invoke(tmp_path, "--version")
    assert result.returncode == 0
    assert result.stdout.strip() == f"newscrawler-local {__version__}"
    assert result.stderr == ""


def test_paths_is_one_json_document_without_creating_data(tmp_path: Path):
    result = invoke(tmp_path, "paths", "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["schema_version"] == "1.0"
    assert all(Path(path).is_absolute() for path in payload["paths"].values())
    assert result.stderr == ""
    assert list(tmp_path.iterdir()) == []


def test_example_check_requires_no_services_or_secrets(tmp_path: Path):
    result = invoke(
        tmp_path, "--config", str(ROOT / "config.example.toml"), "config", "check", "--json"
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["scope"] == "schema_only"
    assert result.stderr == ""


def test_configuration_error_has_json_and_exit_two(tmp_path: Path):
    config = tmp_path / "config.toml"
    config.write_text('[inference]\napi_key = "secret-test-value"', encoding="utf-8")
    result = invoke(tmp_path, "--config", str(config), "config", "check", "--json")
    assert result.returncode == 2
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["errors"][0]["category"] == "configuration"
    assert "secret-test-value" not in result.stdout + result.stderr


def test_config_file_is_required(tmp_path: Path):
    result = invoke(tmp_path, "config", "check", "--json")
    assert result.returncode == 2
    assert json.loads(result.stdout)["status"] == "failed"


def test_unresolvable_profile_path_is_a_configuration_error(tmp_path: Path):
    config = tmp_path / "config.toml"
    config.write_text(
        '[profile]\nfile = "~newscrawler-no-such-user-084ed8/profile.txt"', encoding="utf-8"
    )
    result = invoke(tmp_path, "--config", str(config), "config", "check", "--json")
    assert result.returncode == 2
    assert json.loads(result.stdout)["status"] == "failed"
    assert "Traceback" not in result.stderr


def test_processing_requires_initialized_configuration(tmp_path: Path):
    result = invoke(tmp_path, "run", "--once", "--json")
    assert result.returncode == 2
    assert json.loads(result.stdout)["status"] == "failed"


def test_config_check_is_offline_in_socket_disabled_test_process(
    capsys: pytest.CaptureFixture[str],
):
    assert main(["--config", str(ROOT / "config.example.toml"), "config", "check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "succeeded"


def test_json_contract_is_utf8_even_with_legacy_process_encoding(tmp_path):
    import os

    config = tmp_path / "config.toml"
    config.write_text('"配置" = 1', encoding="utf-8")
    environment = {**os.environ, "PYTHONIOENCODING": "ascii"}
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "newscrawler_local",
            "--config",
            str(config),
            "config",
            "check",
            "--json",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        timeout=15,
    )
    payload = json.loads(result.stdout.decode("utf-8"))
    assert result.returncode == 2 and "配置" in payload["errors"][0]["message"]


def test_fresh_init_is_neutral_and_keeps_existing_files(tmp_path):
    config = tmp_path / "config.toml"
    args = ["--config", str(config), "--data-dir", str(tmp_path / "data"), "init", "--json"]
    result = invoke(tmp_path, *args)
    assert result.returncode == 0
    import tomllib

    data = tomllib.loads(config.read_text())
    assert data["sources"] == []
    assert (tmp_path / "source_plugins").is_dir()
    template_dir = tmp_path / "source_templates"
    assert len(list(template_dir.iterdir())) == 4
    for p in template_dir.glob("*.toml"):
        example = tomllib.loads(p.read_text())
        assert example["sources"][0]["enabled"] is False
        assert "example.test" in example["sources"][0]["url"]
    template = template_dir / "custom_site.py.example"
    template.write_text("operator-owned example change")
    before = config.read_bytes()
    profile = (tmp_path / "profile.txt").read_bytes()
    assert invoke(tmp_path, *args).returncode == 0
    assert config.read_bytes() == before and (tmp_path / "profile.txt").read_bytes() == profile
    assert template.read_text() == "operator-owned example change"
    listed = invoke(tmp_path, "--config", str(config), "sources", "list", "--json")
    assert json.loads(listed.stdout)["sources"] == []
    run = invoke(tmp_path, "--config", str(config), "run", "--once", "--json")
    assert (
        run.returncode == 2 and json.loads(run.stdout)["errors"][0]["category"] == "configuration"
    )
    config.write_text(config.read_text().replace('mode = "external"', 'mode = "service"'))
    serve = invoke(tmp_path, "--config", str(config), "serve", "--json")
    assert serve.returncode == 2
