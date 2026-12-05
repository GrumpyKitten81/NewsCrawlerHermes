"""Archive an existing validated bundle, preserving POSIX executable permissions."""

import os
import platform
import shutil
from importlib.metadata import version
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    destination = root / "dist" / "releases"
    destination.mkdir(exist_ok=True)
    name = (
        f"newscrawler-local-{version('newscrawler-local')}"
        f"-{platform.system().lower()}-{platform.machine().lower()}"
    )
    bundle = root / "dist" / "newscrawler-local"
    shutil.copyfile(root / "LICENSE", bundle / "LICENSE")
    shutil.copytree(root / "docs", bundle / "docs", dirs_exist_ok=True)
    shutil.copytree(
        root / "integrations",
        bundle / "integrations",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copytree(
        root / "packaging",
        bundle / "packaging",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("*.spec", "*.py", "__pycache__"),
    )
    tools = bundle / "scripts"
    tools.mkdir(exist_ok=True)
    for script in ("render_service.py", "render_hermes.py"):
        shutil.copyfile(root / "scripts" / script, tools / script)
    (bundle / "README.md").write_text(
        "# NewsCrawler Local 0.2.0\n\n"
        "Start with the included executable: "
        "`newscrawler-local --config /absolute/config.toml init`.\n"
        "Configure the explicit Strata key source, then run "
        "`doctor --inference --json` and `run --once --json`.\n"
        "The runbook is in docs/RUNBOOK.md. In that document, replace "
        "`uv run --locked newscrawler-local` with the executable path.\n"
        "Service and Hermes generators are included in scripts/. "
        "Strata and Hermes are separate prerequisites.\n"
        "SMTP and scheduling remain disabled until explicitly configured.\n",
        encoding="utf-8",
    )
    archive = shutil.make_archive(
        str(destination / name),
        "zip" if os.name == "nt" else "gztar",
        root_dir=root / "dist",
        base_dir="newscrawler-local",
    )
    print(archive)


if __name__ == "__main__":
    main()
