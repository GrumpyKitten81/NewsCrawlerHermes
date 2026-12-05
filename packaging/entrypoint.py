"""PyInstaller entry point; application logic remains in the package."""

from newscrawler_local.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
