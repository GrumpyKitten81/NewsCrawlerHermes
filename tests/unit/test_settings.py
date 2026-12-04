from pathlib import Path

import pytest

from newscrawler_local.settings import ConfigurationError, load_settings

ROOT = Path(__file__).resolve().parents[2]


def test_example_and_relative_profile_are_valid(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    config = ROOT / "config.example.toml"
    settings = load_settings(config)
    assert settings.profile_path(config) == ROOT / "profile.example.txt"
    assert settings.schedule.daily_times == ["09:00", "12:00", "18:00"]
    assert not settings.smtp.enabled


@pytest.mark.parametrize(
    "content",
    [
        "config_version = 2",
        'timezone = "Not/A_Zone"',
        'mode = "invalid"',
        'unknown = "value"',
        '[inference]\nbase_url = "https://api.openai.com/v1"',
        '[inference]\nbase_url = "http://secret@localhost:8080/v1"',
        '[inference]\nbase_url = "http://localhost:99999/v1"',
        '[inference]\napi_key_env = "OPENAI_API_KEY"',
        '[inference]\nmax_batch_articles = "20"',
        "[inference]\nread_timeout_seconds = 0",
        "[inference]\nmax_parallel_requests = 2",
        '[schedule]\ndaily_times = ["24:00"]',
        '[schedule]\ndaily_times = ["09:00", "09:00"]',
        "[schedule]\ndaily_times = []",
        "[smtp]\nenabled = true",
        '[output]\nformats = ["json", "json"]',
        "[output]\nformats = []",
        "[profile]\nfile = ''",
        '[profile]\nfile = "\\u0000"',
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, content: str):
    config = tmp_path / "config.toml"
    config.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Ungültige Konfigurationsfelder"):
        load_settings(config)


@pytest.mark.parametrize("content", ['[inference]\napi_key = "private-test-value"', 'key = "'])
def test_errors_do_not_echo_raw_values(tmp_path: Path, content: str):
    config = tmp_path / "config.toml"
    config.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigurationError) as error:
        load_settings(config)
    assert "private-test-value" not in str(error.value)
    assert content not in str(error.value)


def test_missing_config_has_safe_error(tmp_path: Path):
    with pytest.raises(ConfigurationError, match="nicht lesbar"):
        load_settings(tmp_path / "missing.toml")


def test_absolute_profile_is_preserved(tmp_path: Path):
    # as_posix keeps TOML basic strings valid on Windows too.
    profile = tmp_path / "custom-profile.txt"
    config = tmp_path / "config.toml"
    config.write_text(f'[profile]\nfile = "{profile.as_posix()}"', encoding="utf-8")
    assert load_settings(config).profile_path(config) == profile.resolve()
