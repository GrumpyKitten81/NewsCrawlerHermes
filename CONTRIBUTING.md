# Contributing

Set up with `uv sync --locked --dev`. The basis is Python 3.12; `uv.lock`
versions concrete dependencies. Keep modules in the `src` layout, place new tests
under `tests/unit/` or `tests/integration/`.

Run the [quality checks](docs/TESTING.md) before a commit.
Optionally enable `uv run --locked pre-commit install`. In case of dependency changes
run `uv lock`, repeat tests and commit `pyproject.toml` along with the lock file.
CI actions are pinned to commit SHAs and are updated via dependency PRs.

Domain logic remains separated from transport and from CLI/Service/Hermes. No I/O during
import or in data models; no real network tests in the standard run. Changes
to the CLI contract, configuration schema or behavior must be updated in README, Runbook and
Changelog. Record essential architectural decisions as the next ADR.

Do not commit own keys, profiles, databases, newsletters and logs.
Do not assume a license for third-party legacy code; check provenance when adopting it.
