"""Install the built wheel with locked runtime dependencies outside the checkout."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check_source_installation import check_sources


def run(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, encoding="utf-8", timeout=180
    )
    return result.stdout


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    wheels = list((root / "dist").glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit("Expected exactly one wheel in dist/; remove old build artifacts first.")
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv is required for the wheel smoke check.")
    with tempfile.TemporaryDirectory(prefix="newscrawler-wheel-") as temporary:
        work = Path(temporary)
        environment = work / "venv"
        run(uv, "venv", "--python", sys.executable, str(environment), cwd=work)
        binary_dir = environment / ("Scripts" if os.name == "nt" else "bin")
        python = binary_dir / ("python.exe" if os.name == "nt" else "python")
        cli = binary_dir / ("newscrawler-local.exe" if os.name == "nt" else "newscrawler-local")
        requirements = work / "runtime.txt"
        run(
            uv,
            "export",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--output-file",
            str(requirements),
            cwd=root,
        )
        run(
            uv,
            "pip",
            "install",
            "--python",
            str(python),
            "--require-hashes",
            "--requirements",
            str(requirements),
            cwd=work,
        )
        run(uv, "pip", "install", "--python", str(python), "--no-deps", str(wheels[0]), cwd=work)
        print(run(str(cli), "--version", cwd=work).strip())
        payload = json.loads(run(str(cli), "paths", "--json", cwd=work))
        if payload["status"] != "succeeded":
            raise SystemExit("Installed CLI failed its JSON contract.")
        run(
            str(python),
            "-c",
            "from importlib.resources import files; "
            "p = files('newscrawler_local'); "
            "assert p.joinpath('py.typed').is_file(); "
            "assert p.joinpath('templates/README.md').is_file()",
            cwd=work,
        )
        config = work / "config.toml"
        initialized = json.loads(
            run(
                str(cli),
                "--config",
                str(config),
                "--data-dir",
                str(work / "data"),
                "init",
                "--json",
                cwd=work,
            )
        )
        if initialized["status"] != "succeeded":
            raise SystemExit("Wheel resources failed initialization.")
        check_sources(cli, work)
        print("Wheel installation, console entry point and package resources verified.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(error.stdout, file=sys.stderr)
        print(error.stderr, file=sys.stderr)
        raise SystemExit(error.returncode) from error
