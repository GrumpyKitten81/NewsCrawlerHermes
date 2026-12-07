# Repository instructions

This is an agent-first application. AI agents are the intended operators and
contributors; people supply goals, preferences and explicit approvals. Treat this
file as the primary entry point before setup, maintenance or extension.

- Read `README.md`, `docs/ARCHITECTURE.md` and `docs/ROADMAP.md` before feature work.
- Keep all maintained documentation, messages, templates and examples in English.
- Preserve the historical meaning of the translated concept in `docs/concept/`;
  document decisions and current behavior separately. Do not claim planned
  capabilities are implemented. The original source is retained in Git history.
- Use Python 3.12+, the `src/newscrawler_local` package, and uv with the committed lockfile.
- Keep imports and data models free of network/database side effects.
- CLI and service must share one processing core. No automatic cloud fallback.
- Keep secrets, profiles and runtime artifacts out of Git and ordinary error output.
- Standard tests must be offline. Use fixtures and temporary directories/databases.
- Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .`,
  `uv run --locked mypy`, `uv run --locked pytest`, `uv build` and
  `uv run --locked python scripts/check_wheel.py` for code changes.
- Update the relevant docs and changelog with changes to public behavior.

## Profile and private data

- `profile.txt` is local and gitignored. On explicit operator request it may be edited
  (interests, language preferences, curation hints). Do not invent personal content.
- Never commit personal data, reader profiles, API keys, env files, fetched feed or
  article content, digests, SQLite databases, logs, backups, or other runtime artifacts.
- Committed stand-ins only: `profile.example.txt` / `src/newscrawler_local/defaults/profile.example.txt`
  (neutral examples) and documented placeholders. Local `config.toml` stays untracked.
- Before staging, verify `.gitignore` coverage (`profile.txt`, `config.toml`, `.env*`,
  `data/`, `*.db*`, logs, backups, outputs). Do not force-add ignored private paths.
- Keep secrets and profile text out of ordinary logs, error messages, commit messages,
  PR bodies, and chat dumps of diffs that would expose them.

## Hermes integration entry points

When this repository is the target for Hermes Agent work, start here:

| Path | Role |
| --- | --- |
| `docs/ONBOARDING.md` | Authoritative zero-manual onboarding workflow (setup from a checkout via Hermes); start here when asked to set the app up |
| `scripts/hermes_onboarding_check.py` | Read-only preflight: machine-readable state and next steps (`--json`) |
| `integrations/hermes/README.md` | Integration guide: skill install, cron wrapper, timeouts, key reference |
| `integrations/hermes/newscrawler-local/SKILL.md` | Interactive Hermes skill; copy into the active Hermes profile as `skills/newscrawler-local/SKILL.md` |
| `integrations/hermes/newscrawler_job.py` | Deterministic `--no-agent` script-job wrapper (stdlib only) |
| `scripts/render_hermes.py` | Renders a fixed-path `newscrawler_job.py` into the Hermes profile `scripts/` directory |
| `README.md`, `docs/RUNBOOK.md` | Operator setup; optional `~/.hermes/.env` + `STRATA_API_KEY` for Strata only |

Hermes schedules or invokes the installed CLI; inference stays inside the app.
Local inference is the default. OpenRouter requires explicit operator opt-in;
see `docs/RUNBOOK.md`. Never copy Hermes keys or silently switch providers.
Use `mode="external"` with Hermes cron; keep exactly one scheduler active. Absolute
app and config paths are required in skill/wrapper setup—do not guess credentials
or profile contents from the repo tree.
