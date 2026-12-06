"""Generate a no-argument script suitable for Hermes --script, without activating cron."""

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name", default="newscrawler_job.py")
    parser.add_argument("--timeout", type=int, default=1860)
    args = parser.parse_args()
    if not args.app.is_absolute() or not args.config.is_absolute() or args.timeout <= 0:
        parser.error("Absolute application/config paths and a positive timeout required")
    if "/" in args.name or args.name in {".", ".."} or not args.name.endswith(".py"):
        parser.error("--name must be a plain .py file name")
    root = Path(__file__).resolve().parents[1]
    source = (root / "integrations/hermes/newscrawler_job.py").read_text(encoding="utf-8")
    source = source.split("if __name__")[0]
    command = ["--app", str(args.app), "--config", str(args.config), "--timeout", str(args.timeout)]
    source += '\nif __name__ == "__main__":\n    raise SystemExit(main(' + repr(command) + "))\n"
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / args.name
    with target.open("x", encoding="utf-8") as stream:
        stream.write(source)
    target.chmod(0o700)
    print(target)


if __name__ == "__main__":
    main()
