# Runbook

Operational responsibility: Define the project operator; establish representation and escalation contact for productive setup. Strata is operated separately and is neither started nor stopped by this app. All data directories must reside on a local disk, outside synchronized cloud/network drives.

## Prerequisites and Installation

Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.12.19 to <0.14 are required.
Provide a local OpenAI-compatible inference backend with a loaded model for evaluation and curation (Strata as standard, alternatively Ollama or LM Studio; see "Model Backends"). The default endpoint is
`http://127.0.0.1:8080/v1`.

Install and initialize the locked dependencies in the checkout:

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init
```

`init` creates configuration, sample profile, and SQLite database as well as disabled source templates under `source_templates/` and the private folder `source_plugins/`
. Existing files are preserved. Manage personal interests exclusively in the non-versioned `profile.txt` and set up sources as described below. The unmodified sample profile must be adjusted before the first run.

Explicit path and model options from `init` are saved only in a **new**
configuration. Make subsequent changes to profile, sources, or data path in `config.toml`.

## Keys and Configuration

Provide the Strata key as `NEWSCRAWLER_STRATA_API_KEY` in the process environment
or reference an explicitly selected file.
For a new installation, initialization can be performed as follows, for example:

```sh
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY
```

With existing configuration, manually add the reference in the existing
`[inference]` section:

```toml
[inference]
api_key_file = "~/.hermes/.env"
api_key_file_variable = "STRATA_API_KEY"
```

The file is read only for the selected key, never executed, copied,
or fully loaded into the environment. Omit `api_key_file_variable` for a file containing exclusively the
raw key. The dedicated environment variable takes precedence. `.env` is not automatically loaded.

Restrict file permissions on secret source, configuration, data, and backups to the respective
user/service. New user directories receive 0700 and private files restrictive permissions,
as far as the operating system supports these modes.

Priority: global CLI options → explicit `NEWSCRAWLER_*` variables → TOML → Defaults.
Supported overrides: `NEWSCRAWLER_MODE`, `NEWSCRAWLER_TIMEZONE`,
`NEWSCRAWLER_DATA_DIR`, `NEWSCRAWLER_PROFILE_FILE`, `NEWSCRAWLER_STRATA_BASE_URL`,
`NEWSCRAWLER_STRATA_MODEL`. The endpoint
must be a loopback address; WSL/remote operation must be set up separately.

Without `--config`, `NEWSCRAWLER_CONFIG` applies, followed by the user configuration directory.
`paths --json` displays effective paths without creating them. Relative paths in TOML
refer to the configuration file. `~` denotes the current user;
named user paths such as `~another-user` are rejected cross-platform.
Standard data resides in user directories determined by `platformdirs`,
exports under `newsletters/`.

## Model backends (Strata, Ollama, LM Studio)

All backends communicate with the OpenAI Chat Completions API on a
loopback address at `/v1` (port required). There is no automatic
fallback: always exactly the configured endpoint is used.

| Backend | `base_url` | API key | `output_mode` |
| --- | --- | --- | --- |
| Strata (default) | `http://127.0.0.1:8080/v1` | required | `validated_json` |
| Ollama | `http://localhost:11434/v1` | none (`require_api_key = false`) | `validated_json` |
| LM Studio | `http://localhost:1234/v1` | none (`require_api_key = false`) | `json_schema` |

Example for a backend without authentication:

```toml
[inference]
base_url = "http://localhost:11434/v1"
model = "qwen3:8b"
require_api_key = false
```

- `require_api_key = false` omits the `Authorization` header if
  no key is found; the error message when a key is missing mentions this option.
- If the backend rejects `response_format` or `reasoning_effort` (HTTP 400/422),
  the error message names the affected parameter and the corresponding
  configuration key. For this, at most 4096 response bytes are examined;
  raw backend error texts are not output, as they may contain private inputs
  or credentials.
- Chat templates with thinking output (e.g., LM Studio) sometimes place completions
  exclusively in `reasoning_content`. This field is accepted only if it fully validates against the response schema — never
 partial prose.
- Small models (e.g., 3B) often do not reliably copy article IDs in large batches; then reduce `max_batch_articles` (e.g., to 5). Failed
  batches remain open and are automatically re-evaluated by the next run.
- Run `doctor --inference --json` after each reconfiguration; it checks reachability (`/health`, otherwise `/v1/models`), model presence, and a structured test completion against the active backend.

Live smoke tests for each backend (load the model first):

```sh
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --json
```

The documented status of live validation is in
[VALIDATION.md](VALIDATION.md).

## Configure sources before the first run

New configurations contain `sources = []`. Remove this line when inserting
the first `[[sources]]` block from `source_templates/` into the private `config.toml`.
Adjust URL and selectors if necessary, then set `enabled=true`.
Without activated sources, `run` and `serve` terminate with Exit 2; `doctor` reports
a warning for this. Existing explicit source lists remain valid unchanged.

Private parsers are located by default in `source_plugins/` next to the configuration.
The plugin is executed only for a selected, activated source entry.
It has the permissions of the app process. Do not install unverified third-party parsers.
Static HTML is processed without a browser; JavaScript rendering, pagination,
and automatic full-text retrieval are not implemented.

Complete examples and error handling: [Sources and Plugins](SOURCES.md).

## Check the first run

After adjusting profile and sources as well as setting up the key reference:

```sh
uv run --locked newscrawler-local --config ./config.toml config check --json
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --delivery none --json
uv run --locked newscrawler-local --config ./config.toml results --latest --format markdown
```

`config check` validates locally without network. `doctor` checks profile,
SQLite integrity, and strata health; with `--inference` additionally the authenticated
model list and a small completion. This confirms the configured
response validation, not domain-specific model quality or server-side enforced
JSON grammar. Evaluate the reference set separately for that.

## CLI reference

Global options come **before** the subcommand. The complete help contains the details:

```sh
uv run --locked newscrawler-local --help
```

| Command | Effect |
| --- | --- |
| `init` | Create configuration, profile, database |
| `config check --json` | Check TOML and schema without network |
| `doctor --inference --json` | Check profile, integrity, health, model list, and completion |
| `run --once --json` | Execute a complete run |
| `run --once --source my_source --delivery none --request-id my-id --json` | Restrict to source, skip delivery, identify task |
| `resume --run-id <id> --json` | Continue open processing without re-crawling |
| `serve` | Scheduler in foreground; requires `mode="service"` |
| `status --json` / `status --run-id <id> --json` / `sources list --json` | Read persisted state |
| `results --latest --format markdown` | Output finished digest |
| `results --id <id> --format html --output <directory> --json` | Re-export snapshot |
| `deliveries list --json` / `deliveries flush --json` | Read outbox or process pending output/delivery |
| `deliveries retry --id <id> --json` | Redeliver known error |
| `cleanup --dry-run --json` | Display due retention |
| `backup --output <new-directory> --json` | Consistent backup |
| `restore --from <backup> --output <new-data-directory> --json` | Check checksums and integrity, restore separately |
| `migrate-legacy --from ../NewsCrawler/news_articles.db --dry-run --json` | Read-only check of legacy inventory; historically import without dry-run |
| `migrate-legacy --from export.jsonl --jsonl --json` | Import Cosmos document export locally |

With `--json`: one JSON document on stdout, diagnostics on stderr. Help and
argparse usage errors are normal CLI outputs. Exit codes: 0 success (even if empty),
2 configuration/authentication, 10 partial result, 20 occupied/already admitted
task, 30 inference, 40 delivery, 1 other error.

## Regular operation

Manually `run --once --json`; status via `status --json`, `sources list --json`, and
`deliveries list --json`. Read results with `results --latest --format markdown`.
HTML/Markdown/JSON files are located under the effective export path.

Standalone: Set `mode="service"` and start `serve` in the foreground or generate and install the
[OS service files](../packaging/README.md).
Default: 09:00, 12:00 and 18:00 in Europe/Madrid. SIGINT/SIGTERM stops new work;
an active worker receives the configured stop deadline, after which only this
worker is terminated. The next run takes over interrupted states under the lock.

Hermes: Stop service, set `mode="external"` and use the
[Hermes guide](../integrations/hermes/README.md). When switching back,
pause the Hermes job, complete running work, then activate the service.
An old heartbeat alone never authorizes taking over a held lock.

## Troubleshooting

| Finding | Action |
| --- | --- |
| Exit 2 | Check configuration fields, profile, key source, model ID and authentication |
| Exit 10 | Check source/export errors in result and source status; partial results are retained |
| Exit 20 | Wait for existing processing/identical job; do not restart in parallel loop |
| Exit 30 | Check strata, total budget, JSON contract or ID errors; then `resume --run-id <id> --json` |
| Exit 40 | Newsletter remains available; check outbox status, specifically redeliver |
| `interrupted` | `resume` processes open data without a new crawl; a new `run` additionally fetches sources |
| Export missing/corrupt | `results --id <id> --format html --output <destination> --json`; original snapshot remains authoritative |
| Source HTTP 403 | Check provider access; other sources continue running, no bypassing of access blocks |
| Schema unknown | Use matching app version/backup; never force old binary against new schema |

stdout contains exactly one document with `--json`, diagnostics go to stderr. Service logs
are collected via systemd/journal, launchd log paths or WinSW respectively.
Service run status is additionally stored in SQLite. Do not include complete prompts or
credentials in support reports. Set up log rotation on the service host.

## Setting up SMTP and Clarifying Delivery

SMTP is disabled. To enable, add complete settings:

```toml
[smtp]
enabled = true
host = "smtp.example.com"
port = 587
tls = "starttls"
username = "reader@example.com"
password_env = "NEWSCRAWLER_SMTP_PASSWORD"
sender = "reader@example.com"
recipients = ["reader@example.com"]
```

Alternatively `tls="tls"` with the matching port. Certificate verification remains active.
The password is only required when delivery is enabled. `--delivery none`
suppresses sending and adding new SMTP jobs for this run.

`deliveries flush --json` processes exportable newsletters and `pending` jobs,
without crawl or model. `deliveries retry --id <id> --json` repeats known errors.
For `unknown`, first clarify with the mail server/recipient using Message-ID. Only after
deliberate consideration add `--accept-duplicate-risk`. SMTP offers no guaranteed
exactly-once delivery; stable Message-IDs do not replace this check.

## Backup, Restore and Upgrade

```sh
uv run --locked newscrawler-local --config ./config.toml backup --output /absolute/new/backup-path --json
uv run --locked newscrawler-local restore --from /absolute/backup-path --output /absolute/new/data-path --json
```

The backup uses the SQLite backup API and includes profile, original configuration,
available exports and SHA-256 manifest. Secret files are not copied.
Choose a backup target separate from the export path. Interval, external backup medium
and retention must be set up by the operator.

Restore checks all manifest files and SQLite integrity. Only a **new** target is
allowed. Then separately copy `config.original.toml` and adapt `[storage].data_dir`,
`[profile].file`, `[output].directory` as well as the secret reference to the restore target.
Newsletters are re-exported from snapshots during the next run/outbox flush
so that old absolute paths are not reused. Historical
`sent` deliveries are not resent; interrupted `sending` are `unknown`.
Before switching to production, check quantities, samples, `doctor` and a test export.

Upgrade: Stop scheduler, check end of active work, create backup, install new package
check `doctor` and test export, start scheduler. Rollback only with
matching schema or independently verified restore. No untested down-migration.

## Migration and Retention

`migrate-legacy --from ../NewsCrawler/news_articles.db --dry-run --json` checks the
legacy inventory in read-only mode. Do not import without a dry run; repetitions are
detected by file fingerprint. `--jsonl` accepts exported Cosmos documents.
Legacy hashes, title translations, raw date values and original relevance remain
preserved as provenance. Unclear time zones are reported, not silently treated as UTC.
Imported articles are historical and blocked from automatic delivery.

Maintenance runs at most weekly before a processing run. Check beforehand with
`cleanup --dry-run --json`. Calendar-based defaults: six months of content,
twelve months of identity markers. Open reviews, non-exported newsletters and
unconfirmed deliveries are protected. Exports are only deleted within the
configured export directory. Backups are subject to their own retention rules.

## Quality and Delivery

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv build
uv run --locked python scripts/check_wheel.py
uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
```

Standard tests are offline. CI covers Python 3.12 on Linux/macOS/Windows as well as
3.13/3.14 on Linux. The manual bundle workflow builds on each target system.
Optional commit hooks: `uv run --locked pre-commit install`.

Further details: [Test Strategy](TESTING.md), [Package and Bundle Builds](../packaging/README.md),
[Validation Evidence](VALIDATION.md) and [Open Acceptances](ROADMAP.md).

## Explicit OpenRouter opt-in

Local inference remains the default. OpenRouter is the only supported
cloud endpoint; neither a local error nor an existing Hermes key
activates cloud usage. In the existing `[inference]` section, for example:

```toml
[inference]
provider = "openrouter"
allow_cloud = true
base_url = "https://openrouter.ai/api/v1"
model = "google/gemini-3.1-flash-lite"
output_mode = "json_schema"
require_api_key = true
api_key_env = "NEWSCRAWLER_OPENROUTER_API_KEY"
api_key_file = "~/.hermes/.env"
api_key_file_variable = "OPENROUTER_API_KEY"
max_batch_articles = 5
max_output_tokens = 2048
max_retries = 2
```

This is explicit authorization to transmit the loaded interest profile,
the respective source rules and article previews to OpenRouter and the model
provider selected there: temporary article IDs, source IDs, language, titles up
to 300 characters, teasers up to 500 characters for evaluation or up to 200 characters
for curation. The app does not send a database file or profile file as an attachment;
the profile text is part of the request. API keys are sent only as
authentication headers to OpenRouter. The dedicated environment variable takes
precedence over the explicitly named key file. No automatic search
in Hermes profiles and no adoption of the local Strata key.

The API uses an explicitly selected model, no auto-router and no
model list for fallbacks. `require_parameters=true` prevents silently ignoring
requested parameters; `allow_fallbacks=false` disables OpenRouter's provider fallbacks.
`data_collection="deny"` restricts the provider selection according to OpenRouter data policies,
but is not a guarantee of local processing or complete non-storage.
See [OpenRouter Routing](https://openrouter.ai/docs/guides/routing/provider-selection)
and [Structured Outputs](https://openrouter.ai/docs/guides/features/structured-outputs).
Unsupported formats/parameters return errors instead of silent adjustments.
`reasoning_effort` is mapped to `reasoning.effort` with OpenRouter; support
depends on the specific model. When switching from Strata, remove its
`reasoning_effort` entry if applicable.

`doctor --inference` checks the model list and performs a paid small
completion. `doctor` without `--inference` only checks reachability with OpenRouter
via `/models`, not account, balance or model quality. HTTP 402 reports
balance/spending limits with exit code 2; 401/403 authentication issues, 404 an
unavailable model or endpoint. For 429/5xx errors, the configured
limited retries and the overall deadline apply. Even failed or
repeated requests can incur costs; the app does not replace account budget.
Prices, context and rate limits are model/provider-dependent and must be checked before use in the
[Model Catalog](https://openrouter.ai/models) and under
[Limits](https://openrouter.ai/docs/api/reference/limits). Set spending limits
in the OpenRouter account or on the key. A configured model is not
automatically replaced: explicitly configure a new model and check again.
Changes to provider, endpoint, model and revision change the evaluation fingerprint;
articles already issued remain protected against reissuing.

A small real end-to-end test using exclusively invented data, a temporary
database, and a neutral profile (no SMTP, no real news sources):

```sh
uv run --locked python scripts/smoke_openrouter.py --allow-cloud --model google/gemini-3.1-flash-lite --key-file ~/.hermes/.env
```

This test is paid and does not belong to the standard tests. It requires
`--allow-cloud`, uses JSON schema, and a maximum of 256 output tokens per request.
The existing local configuration is not changed. To return to the local
model `provider="local"`, `allow_cloud=false`, local endpoint and its model
as well as key reference set it. No automatic switch takes place.

Claude and Codex CLI are not supported inference backends of this version.
A later CLI integration requires its own process adapter with controlled
permissions, time limits, and the same JSON/ID contract; it does not start implicitly by
selecting OpenRouter.


### Newsletter rejection diagnostics

For comparison or troubleshooting, set `include_rejected = true` in the existing
`[output]` section of your private `config.toml` (default: false). HTML, plain-text
mail and JSON then include all current-run initial rejections, final curation
exclusions (including source quotas and intermediate rounds), and screening
errors separately, with source, title and article URL when available. There is no
20-item cap. A run with decisions but no selected articles can generate a
diagnostics-only digest. Unchanged cached articles are not repeated. The complete
technical trace remains available through `diagnose run`.
