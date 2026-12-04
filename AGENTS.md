# Repository instructions

- Read `README.md`, `docs/ARCHITECTURE.md` and `docs/ROADMAP.md` before feature work.
- Preserve the historical concept in `docs/concept/`; document decisions and current
  behavior separately. Do not claim planned capabilities are implemented.
- Use Python 3.12+, the `src/newscrawler_local` package, and uv with the committed lockfile.
- Keep imports and data models free of network/database side effects.
- CLI and service must share one processing core. No automatic cloud fallback.
- Keep secrets, profiles and runtime artifacts out of Git and ordinary error output.
- Standard tests must be offline. Use fixtures and temporary directories/databases.
- Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .`,
  `uv run --locked mypy`, `uv run --locked pytest`, `uv build` and
  `uv run --locked python scripts/check_wheel.py` for code changes.
- Update the relevant docs and changelog with changes to public behavior.
