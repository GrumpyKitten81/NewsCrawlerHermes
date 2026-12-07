# Architecture

An installable Python package in the `src` layout, a common processing core,
SQLite and a machine-readable CLI. Strata and Hermes remain externally managed.
The local standard path does not require Azure, OpenAI or Google Translate SDKs.
The root structure is justified in [ADR 0001](adr/0001-python-package-at-repository-root.md).

| Module | Responsibility |
| --- | --- |
| `cli.py`, `settings.py`, `paths.py` | Bootstrap, TOML/Pydantic, explicit overrides and absolute local paths |
| `models.py`, `repository.py`, `migrations/` | Pure contracts, SQLite transactions, schema ID/-version/-checksum |
| `sources/` | Generic dispatcher, limited HTTP transport, RSS/Atom/HTML parsers and private plugins |
| `inference/`, `evaluation.py`, `refinement.py` | One Strata client, strict JSON contracts, profile/prompt fingerprint and curation |
| `pipeline.py` | Common resumable use case |
| `delivery/`, `templates/` | Snapshot rendering, atomic exports, persisted SMTP outbox |
| `runtime/` | OS locks, overall deadline, scheduler, controlled worker processes and diagnostics |
| `maintenance.py` | Backup/restore, retention and historical import |

## Processing and Resumption

Under the exclusive processing lock: take over orphaned run/delivery states,
perform overdue maintenance, process pending exports/deliveries, fetch sources
and store data before inference. Then evaluate open content versions,
curate relevant candidates, transactionally save newsletters including membership and
delivery orders, and export files atomically.

HTTP validators are updated only after successful parsing and storage.
A 304 response does not prevent editing of already open evaluations.
No SQLite transaction is held across a network call. WAL, Foreign Keys,
Busy-Timeout and short transactions are active. Unknown schemas or changed
migration checksums are rejected. Before future schema upgrades, a
backup and a new migration are required; no automatic down-migration.

Article identity and content versions are separate. Stable source GUIDs are
preferred; canonical URLs remove only known tracking parameters. Source origin
is preserved. Exactly identical title/teaser/language combinations are merged
across different URLs and sources before inference as well. Articles already contained in a newsletter are not automatically
reissued even after content/profile changes. Unselected
candidates receive a curation record; technical errors remain open.
Historical imports remain excluded from automatic evaluation and delivery.

The evaluation cache contains profile, all source rules, prompt version, endpoint,
model identifier, explicit `model_revision` and JSON mode. Changes to weights
or runtime under the same identifier are marked by a new `model_revision` in TOML;
the app does not invent an automatically determined weight fingerprint.
Profile contents and keys do not end up in the normal log.

## Error and Security Model

Evaluation: `pending`, `relevant`, `irrelevant`, `error`. Run: `running`, `succeeded`,
`partial`, `failed`, `interrupted`. Newsletter: `ready`, `rendered`, `error`.
SMTP: `pending`, `sending`, `sent`, `failed`, `unknown`.

Local inference remains the default. `provider="openrouter"` additionally requires
`allow_cloud=true`, the strictly limited HTTPS endpoint and a dedicated
key. The same API adapter and the same pipeline handle both paths.
There is no automatic switching between local inference and cloud.
Large UUIDs are mapped to short temporary IDs in the model call and translated back after
strict validation. `reasoning_effort` is sent only with explicit
configuration; the sample configuration uses the locally verified `none`.
An intentionally selected dotenv file is searched exclusively for the named
key, without shell execution or variable expansion. There is no
cloud fallback. Model responses must pass type, field and expected ID set
validation. Source limits are additionally enforced deterministically. Large
candidate sets are budgeted and curated in multiple stages.

HTML uses Jinja2 autoescaping and `nh3`, without images or active content. Article URLs
must be HTTP(S). Markdown is generated from cleaned text. Atomic exports
come exclusively from the persistent snapshot, not from a new inference.

## Service and Hermes

The service has its own scheduler lock and starts the CLI as a controlled worker per time window. This uses the same core and the same processing lock.
After stop/timeout, only its own worker is terminated and collected.
Persisted states allow resumption after a hard abort.

Time windows use UTC identities; times of day are calculated in the configured
IANA time zone. Non-existent DST times are omitted, duplicate local
times run only in their first occurrence. After a failure, at most the
most recent missed appointment is caught up. The first service start sets a cursor;
`run_on_start=false` then does not generate an additional run.

In Hermes mode, no app scheduler runs. A standalone standard library wrapper
checks JSON and exit code, stays silent without digest and normalizes exit 20.
Hermes handles reporting, not the substantive re-evaluation.

## Source Types and Private Configuration

Sources are empty by default. `config.toml` contains the concrete selection;
`source_plugins/`, in addition to configuration, explicitly contains named private
Python parsers. Both remain outside package resources and are ignored by Git.
Neutral templates are provided as package resources and are copied to `source_templates/` by `init` without
overwriting existing files.

The dispatcher processes `rss`, `html` and `plugin`; the pipeline contains no
provider branching. HTML uses configurable CSS selectors. Private parsers
implement `parse(content: bytes, source: SourceConfig, limit: int) -> list[Article]`.
They receive the response bytes of the shared HTTP transport and are trusted
local code, not a sandbox. Only selected activated plugins are executed;
`doctor` checks readability/fingerprint without importing them.

Source configuration and exact plugin bytes are included in the parser fingerprint.
Modified parsers invalidate HTTP validators and the evaluation fingerprint;
content identity, already published articles and database history remain preserved.
For the overarching evaluation fingerprint, activated but unselected
plugins are also read, but not executed. Missing unselected plugins do not block
a targeted run. Selectors and plugin code are never part of normal
error messages. Details: [Sources and Plugins](SOURCES.md).

## Explicit OpenRouter inference

The provider is part of the evaluation fingerprint. OpenRouter uses an explicit
model, strict parameter support, disabled provider fallbacks and the
data policy `data_collection="deny"`. API errors, missing models and
credit issues are made visible; technical errors remain resumable.
Data transfer, costs and the opt-in live test are described in the [Runbook](RUNBOOK.md).
Other cloud endpoints and CLI inference adapters are not implemented.
