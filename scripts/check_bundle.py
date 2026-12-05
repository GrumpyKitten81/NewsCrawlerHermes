"""Smoke-test a frozen bundle outside the checkout, including init resources."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from check_source_installation import check_sources


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    app = (
        root
        / "dist"
        / "newscrawler-local"
        / ("newscrawler-local.exe" if os.name == "nt" else "newscrawler-local")
    )
    with tempfile.TemporaryDirectory(prefix="newscrawler-bundle-") as name:
        work = Path(name)

        def run(*args: str) -> str:
            result = subprocess.run(
                [str(app), *args], cwd=work, encoding="utf-8", capture_output=True, timeout=60
            )
            if result.returncode:
                raise RuntimeError(result.stderr or result.stdout)
            return result.stdout

        print(run("--version").strip())
        init = json.loads(
            run(
                "--config",
                str(work / "config.toml"),
                "--data-dir",
                str(work / "data"),
                "init",
                "--json",
            )
        )
        assert init["status"] == "succeeded"
        check = json.loads(run("--config", str(work / "config.toml"), "config", "check", "--json"))
        assert check["status"] == "succeeded"
        assert (work / "data" / "newscrawler.sqlite3").is_file()
        assert (work / "profile.txt").is_file()
        check_sources(app, work)
        print("Frozen entry point, configuration, profile, timezone and SQL resources verified.")


if __name__ == "__main__":
    main()
