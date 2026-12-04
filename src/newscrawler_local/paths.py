"""Determine platform-specific paths without creating directories."""

from dataclasses import dataclass
from pathlib import Path

from platformdirs import PlatformDirs


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path
    data_dir: Path
    log_dir: Path

    @classmethod
    def default(cls) -> "AppPaths":
        dirs = PlatformDirs("newscrawler-local", appauthor=False, roaming=False)
        return cls(
            config_dir=dirs.user_config_path.resolve(),
            data_dir=dirs.user_data_path.resolve(),
            log_dir=dirs.user_log_path.resolve(),
        )

    def as_dict(self) -> dict[str, str]:
        return {
            "config_dir": str(self.config_dir),
            "data_dir": str(self.data_dir),
            "log_dir": str(self.log_dir),
        }
