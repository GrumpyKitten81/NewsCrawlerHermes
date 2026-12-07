# Implementation Plan: Local NewsCrawler with Strata and Hermes Agent

> English translation of the historical plan dated December 5, 2026. Its original
> version remains in Git history. This document records plans and observations
> at that time; implemented behavior and later validation are documented separately.

As of December 5, 2026. Analyzed project revision: commit `7a9ea68`.

This document describes the implementation of a standalone locally running application based on the existing NewsCrawler functionality. It is an implementation plan; the described new commands, modules and configuration files are yet to be implemented. Existing runtime files and cloud resources were not modified for this planning.

## 1. Goal and Architectural Decision

The new application collects news from the existing RSS/Atom and HTML sources, identifies already known articles, evaluates new articles based on the interest profile, curates a newsletter and stores results locally. All model calls go to the existing local Strata instance. Azure and OpenAI as external services are not required for the new application.

A **Python package with a shared processing core, SQLite and a machine-readable CLI** is recommended. This core supports two equivalent operating modes:

1. **Service Mode:** A background process independently handles scheduling, processing and maintenance. Hermes is not required for this.
2. **Hermes Mode:** Hermes starts the CLI for one completed run at a time. No own scheduler and no persistent process runs in the NewsCrawler app.

The processing remains identical in both modes. Hermes is the requester and optional reporting channel; article evaluation takes place within the application via Strata.

### Required starting assumptions

| Topic | Requirement for Implementation |
| --- | --- |
| Target Systems | Windows, macOS and Linux; the model runtime must separately support the respective hardware |
| Existing Inference | Strata on `127.0.0.1:8080` |
| API Basis for Planning | `http://127.0.0.1:8080/v1`; documented OpenAI-compatible interface, no OpenAI cloud call |
| Locally Reported Model | `qwen3.8-flash-next-iq3_s` |
| Database | SQLite in the local application data directory |
| Integration | CLI with JSON contract; Hermes skill and cron wrapper |
| Output | Locally stored HTML, Markdown and JSON results; SMTP optional |
| Scheduling | Default 09:00, 12:00 and 18:00 in `Europe/Madrid` |
| Operating Mode | Exactly one scheduler owns the schedule: App-Service or Hermes |

### Distinction from "Local"

Interest profile, evaluation, database and newsletter generation remain on the computer. News retrieval still requires internet access. SMTP and any Hermes delivery to messengers transmit content to the respectively configured providers. Without SMTP and messenger, the local result export is sufficient.

A fully internet-disconnected mode can process existing data and stored feed files, but cannot fetch new online news. Furthermore, a local NewsCrawler does not automatically make a separately configured Hermes cloud model local; for fully local agent calls, Hermes must also be connected to Strata.

## 2. Review Basis and Confirmed State

### 2.1 Project analysis

Specifically read were `main.py`, `function_app.py`, all nine source plugins, `news_article.py`, `article_document.py`, `article_repository.py`, `cosmos_config.py`, `article_evaluator.py`, `newsletter_refiner.py`, `news_mailer.py`, `openai_config.py`, `config.py`, the dependencies, test configuration and deployment workflow. README and architecture documentation were compared with the code.

The existing file `news_articles.db` was checked exclusively in read-only mode for schema and quantities: **93 records, 93 distinct hashes, three sources**. This is an existing local legacy dataset, but not proof of an active SQLite backend: The current entry points use `ArticleRepository` with Cosmos DB.

The application was not executed. No articles were fetched, no emails sent, and no cloud integration tests started. The analysis therefore provides architecture and code findings, but no confirmation of current feed availability or production quality.

### 2.2 Verification of the Local Strata Instance

Based on the user's specification regarding port 8080, two read-only HTTP queries were performed:

| Query | Observation | Conclusion |
| --- | --- | --- |
| `GET http://127.0.0.1:8080/health` | HTTP 200; `service=strata`, `status=ok`, `loaded=true` | Local service reachable; model loaded as reported by the service |
| Model specification in health result | `qwen3.8-flash-next-iq3_s` | Use this identifier as initial configuration and confirm it with authentication |
| Context specification in health result | `max_context=204800` | Reported upper limit; no reason to fill batches up to this size |
| `GET http://127.0.0.1:8080/v1/models` without key | HTTP 401 with authentication error | API key required; do not plan for a dummy key |
| Further health details | `images=true`, `image_generation=false`, `api_key=true` | No image capabilities are needed for the text-based message pipeline |

**Not yet verified:** authenticated model list, successful chat completion, JSON schema enforcement, sampling/reasoning parameters, actual runtime and quality. A healthy health result does not confirm these capabilities. For planning purposes, no keys were sought or output from other applications.

The Strata documentation describes the API under `/v1` and various platform backends. Strata is the inference runtime; the specifically loaded language model must be distinguished from it. The local implementation should neither bundle model weights nor replace Strata. It uses the existing installation. See [Strata project](https://github.com/Niko1221/Strata) and [Strata API on macOS](https://github.com/Niko1221/Strata/blob/main/docs/MAC.md).

## 3. As-Is Architecture and Specific Change Requirements

### 3.1 Existing workflow

```text
main.py / Azure-Timer in function_app.py
  → dynamically load source plugins
  → fetch RSS/Atom or HTML and create NewsArticle
  → optional Google translation in the article constructor
  → check for duplicates in Cosmos DB
  → OpenAI batch evaluation using original titles
  → store evaluated articles in Cosmos DB
  → OpenAI refinement inside the mailer
  → assemble HTML and deliver through Gmail SMTP
```

Existing sources: Ars Technica, CNN Tech, Entrepreneur, Golem, Handelsblatt Technology, Heise, Málaga, ntv Business, and Wired. Eight plugins process RSS/Atom; Málaga processes HTML. The existing content consists primarily of feed summaries or teasers; systematic full-text retrieval is currently not part of the feature set.

### 3.2 Findings and Consequences

| Component | Observed in Code | Consequence for Local Application |
| --- | --- | --- |
| `main.py`, `function_app.py` | Similar pipeline implemented twice; differing error handling and handling of discarded articles | Create a shared `run_pipeline()` use case |
| `article_repository.py` | Cosmos client, database, and container are initialized when creating the repository | Local repository with SQLite; decouple cloud code from the local installation path |
| `news_article.py` | Data object partially translates via Google in the constructor; additionally 3.1 seconds pause | Data model without I/O; multilingual evaluation, translation only explicit and local |
| `news_article.py` | MD5 over title plus content | Separate identity and content version; preserve legacy hashes during migration |
| `article_evaluator.py` | OpenAI client without local base URL; mandatory OpenAI key and model whitelist | Configure Strata client with local endpoint and separate key |
| `article_evaluator.py` | `reasoning_effort`, `seed`, and strict JSON schema hardcoded | Verify supported parameters and send them specifically per capability |
| `article_evaluator.py` | Errors or missing response keys are treated as "not relevant" | Store technical errors separately from editorial rejection |
| `newsletter_refiner.py` | Second direct OpenAI call; on errors, all articles are accepted | Also use Strata; no unnoticed quality change on errors |
| `newsletter_refiner.py` | Global curation uses the context of the first article | Explicitly pass global profile and source rules |
| `news_mailer.py` | Curation, HTML generation, and SMTP mixed | Separate curation, rendering, and delivery |
| `news_mailer.py` | Gmail password check already during import | Check SMTP dependencies only when delivery is activated |
| `main.py` | `.env` is loaded only after importing the mailer | Ordered bootstrap: configuration before initialization of external adapters |
| `news_mailer.py` | Feed content interpolated directly into HTML | Escape titles, sanitize HTML, enforce safe links |
| `function_app.py` | Process-local Boolean lock | Cross-process operating system lock and persisted run identity |
| Both entry points | Articles are saved before successful newsletter delivery | Log evaluation and delivery separately; unsent articles remain deliverable |
| `function_app.py` | Mail return value is not evaluated, success is logged anyway | Mark delivery as successful only upon confirmed adapter result |
| Plugins | Network retrieval and parsing coupled; mostly no central HTTP timeouts | Centralize HTTP transport and verify parsers based on stored responses |
| `MalagaNewsPlugin.py` | Each article receives the overview page URL | Extract actual article permalinks before URL deduplication becomes active |
| `pytest.ini` | Test discovery only under `test/` | Separate duplicate test directory `tests/python/` is not captured by default |
| Tests | Some supposedly local tests call real websites; duplicate test copies flow | Cleanly mark network tests; test actual pipeline instead of reconstructed loops |
| Deployment and Documentation | README mentions, among others, 08:55 warmup; code contains 08:50. Local Python 3.11, Workflow 3.12 | Define runtime and schedule centrally; use code as analysis basis |

### 3.3 Reuse and Replace

**Reuse:** Source addresses, known parsing rules, interest profile from `config.py`, Heise special rules, domain-specific prompt ideas, grouping by source, and parts of the time normalization from `ArticleDocument`.

**Targeted replacement:** Cosmos persistence, Azure triggers, cloud model configuration, translation in the data model, and coupling between newsletter and SMTP. The current Azure path remains during the development of the local app until its acceptance is complete.

The existing refiner should remove cross-source story duplicates and keep at most three articles per source. This has so far been a prompt instruction. The local app validates IDs and additionally enforces the quantity limit deterministically.

## 4. Scope of the First Full Version

### Required capabilities

- Adopt all nine existing sources with individually activatable configurations.
- Apply global interest profile and supplementary source rules.
- Directly evaluate German, English, and Spanish; preserve original titles.
- Recognize already known content before re-inference.
- Perform relevance scoring and newsletter curation entirely via Strata.
- Allow retrying faulty evaluations without treating them as rejections.
- Save newsletters locally as HTML, Markdown, and JSON.
- Offer optional SMTP sending with independent delivery status.
- Provide service mode and one-off CLI run with identical business logic.
- Support Hermes invocation and Hermes cron operation documented and tested.
- Handle restarts, parallel start attempts, and temporary failures in a controlled manner.
- Provide Windows, macOS, and Linux as installable and tested targets.
- Cover retention, backup, and restoration of local data.

### Later, Optional Extensions

A local web interface for sources, profile, run history, and newsletter preview is a possible second expansion stage. The first version is fully operable via CLI and exported reports and usable as a background service. A native desktop interface, system tray, full-text crawling, vector database, multiple users, and an MCP server are not required for the specified operating modes.

## 5. Target architecture

```mermaid
flowchart TD
    H[Hermes Agent: invocation or cron] --> C[CLI: run / status / results]
    OS[Operating system service manager] --> S[serve: scheduling]
    C --> P[Shared news pipeline]
    S --> P
    P --> F[Source fetching and parsing]
    F --> N[Normalization and deduplication]
    N --> E[Relevance evaluation]
    E --> R[Cross-source curation]
    E --> L[Strata adapter]
    R --> L
    L --> M[Local Strata API: port 8080]
    P --> DB[(SQLite: articles, evaluations, runs, delivery)]
    R --> O[Newsletter renderer]
    O --> A[Local HTML/Markdown/JSON files]
    O --> D[Optional SMTP delivery]
```

### 5.1 Proposed package structure

```text
local_app/
  pyproject.toml
  src/newscrawler_local/
    __init__.py
    __main__.py
    cli.py
    settings.py
    models.py
    pipeline.py
    evaluation.py
    refinement.py
    repository.py
    migrations/
    sources/
      registry.py
      http.py
      rss.py
      malaga.py
    inference/
      strata.py
      schemas.py
    delivery/
      renderer.py
      smtp.py
      outbox.py
    runtime/
      scheduler.py
      locking.py
      health.py
    templates/
  config.example.toml
  integrations/hermes/
    newscrawler-local/SKILL.md
    newscrawler_job.py
  packaging/
    linux/
    macos/
    windows/
  tests/
    unit/
    integration/
    fixtures/
```

`local_app/` is initially a separately installable package in the existing repository. This means the local installation does not need Azure dependencies, while the existing deployment can continue to exist. Parsers and profile are adopted in a controlled manner; no two independently maintained new pipelines are created. A later common package restructuring of the Azure path is a separate decision.

### 5.2 Technology decisions

| Task | Planned Implementation | Rationale |
| --- | --- | --- |
| Runtime | Python 3.12 as initial release basis | Matches existing CI runtime; test on all target systems |
| Models and Contracts | Pydantic 2 | Already present in the project; input and output validation |
| CLI | Standard library `argparse` | Small dependencies, stable automation |
| Configuration | TOML, `tomllib`, Pydantic; sensitive values separately | Clear local configuration without custom DSL |
| HTTP and Inference | `httpx` with explicit base URL | Direct local HTTP client without mandatory OpenAI SDK |
| Database | `sqlite3` and versioned SQL migrations | Sufficient for a single machine; no database service required |
| RSS/Atom and HTML | `feedparser`, BeautifulSoup; explicitly package required parser | Adopt existing logic and separate transport |
| HTML Output | Jinja2 with autoescaping; additionally sanitize feed HTML | Decouple rendering from sending |
| Directories | `platformdirs` | Unified selection of platform-specific paths |
| Locks | `portalocker` for exclusive process locks | Same locking strategy on Windows, macOS, and Linux |
| Scheduling | Small loop for fixed times of day, `zoneinfo`, `tzdata` | The three daily times and maintenance do not require a general workflow scheduler |
| Distribution | Initially wheel; then PyInstaller directory bundle | Developer installation and executable app without separate Python installation |

There are suitable cross-platform libraries for directories and locks: [platformdirs](https://pypi.org/project/platformdirs/) and [Portalocker](https://portalocker.readthedocs.io/en/latest/). The exact dependency versions will be fixed after the first compatibility test. An ORM, Redis, Celery, and containers are not necessary for this architecture.

## 6. Processing, States, and Resumption

### 6.1 Run sequence

1. Load and validate configuration; determine absolute data, profile, and output paths.
2. Acquire an exclusive processing lock for this data directory; check run ID and idempotency key.
3. Register the run with configuration, profile, and prompt versions.
4. Fetch sources with limited concurrency and mandatory HTTP timeouts.
5. Normalize parser results and store them locally before inference.
6. Determine new or changed content; skip versions that have already been successfully rated.
7. Send open articles to Strata in limited batches and validate responses.
8. Curate relevant, not-yet-output articles across sources.
9. Store newsletter membership and delivery order transactionally.
10. Write output files initially to temporary locations and move them atomically to their target paths.
11. If enabled: execute SMTP delivery and store the result independently of the rating.
12. Complete the run, output a structured summary, and release the lock.

In the event of a Strata outage, already fetched articles are retained. A subsequent run must also process open database entries if the feed no longer contains new articles in the meantime. Similarly, a pending newsletter must remain deliverable without re-evaluating the model.

### 6.2 Domain and Technical States

| Object | States | Meaning |
| --- | --- | --- |
| Rating | `pending`, `relevant`, `irrelevant`, `error` | Error is a separate category and remains retryable |
| Newsletter | `draft`, `ready`, `rendered`, `error` | Generation and output are traceable |
| SMTP Delivery | `pending`, `sending`, `sent`, `failed`, `unknown` | `unknown` indicates unclear acceptance by the mail server |
| Run | `running`, `succeeded`, `partial`, `failed`, `interrupted` | Partial errors and process interruptions remain visible |

A Refiner error does not make articles previously rated as relevant irrelevant. The newsletter remains incomplete without a silent fallback path and is curated again. Sources and ratings that have already been successfully processed are not unnecessarily repeated upon resumption.

After a process interruption, an old `running` entry may only be taken over as `interrupted` once the exclusive processing lock has actually been acquired. An outdated heartbeat alone does not justify repeating a potentially still active processing in parallel.

### 6.3 Error policy

- Source failure: continue processing other sources; report the run as `partial`. Mark successfully generated partial outputs as such.
- HTTP or inference timeout: limited retries with backoff and an overall deadline.
- HTTP 401/403 at Strata: clearly report configuration errors; no repeated blind requests.
- Unsupported inference parameters: identify during the compatibility test; no arbitrary removal on every run.
- Invalid model response: request once in a controlled manner again; then leave the affected rating as `error`.
- Incomplete ID set: do not rate the batch as complete; do not automatically reject missing articles.
- Database full or not writable: terminate the run with an error; do not claim success or lost delivery.
- No new relevant articles: successful run without a new newsletter; process pending deliveries nonetheless.
- Programming error: fail visibly and log the run context; no blanket reinterpretation as “no articles”.

## 7. Local Data Storage

### 7.1 Proposed schema

| Table | Key Fields and Constraints |
| --- | --- |
| `schema_migrations` | Version number, timestamp, checksum |
| `sources` | Stable source ID, type, URL, language, activation, additional rules, ETag, Last-Modified, last error |
| `articles` | Article ID, current content version, canonical URL, original title, language, teaser, publication/fetch date, `legacy_hash` |
| `article_sources` | Article ID, source ID, feed GUID, original URL, first/last discovery; unique source identity |
| `article_versions` | Article ID, SHA-256 content hash, normalized content, capture timestamp |
| `evaluations` | Article version, profile hash, source rule hash, prompt version, model/runtime fingerprint, state, decision, error, attempt count |
| `runs` | Run ID, unique idempotency key, trigger, start/end, status, metrics, configuration hash |
| `run_sources` | Run ID, source ID, status, counts and errors |
| `newsletters` | Newsletter ID, profile hash, content hash, status, output locations, creation timestamp |
| `newsletter_items` | Newsletter ID, article ID/version, source, rank; unique membership |
| `deliveries` | Newsletter ID, channel, recipient identifier, status, message ID, attempt count, error; unique delivery order |
| `runtime_state` | Service heartbeat, completed time windows and last maintenance timestamp |

Evaluations are reused via the key comprising article version, profile, rules, prompt, and model configuration. A change in profile or model can specifically trigger a re-evaluation without overwriting article identity or previous newsletters.

### 7.2 Identity and Deduplication

1. Prefer stable, source-specific feed GUIDs when reliably available.
2. Use the canonical article URL supplementarily. Only remove known tracking parameters; preserve semantic query parameters.
3. If neither is reliably available: controlled fallback key from source and normalized title; store uncertainty.
4. Detect content changes as a new version without automatically triggering a second delivery of the same message.
5. Check for exact equality before using the model; subsequently merge similar stories in the refiner.
6. Exclude articles already issued from the next digest via persisted newsletter membership.

**Málaga special case:** The current shared overview link must not trigger a URL-uniqueness rule that reduces all reports to a single article. Extract real links and test the case with multiple news items from the same fetch.

If the same story is found in multiple sources, all source attributions are retained. The display source is determined during curation. A rejection or postponement in the refiner is logged separately from the original relevance decision.

### 7.3 SQLite Operation, Backup and Retention

- Use WAL mode, enabled foreign keys, `busy_timeout`, and short write transactions.
- Do not keep a database transaction open during network requests or inference.
- Store the database on local disk; do not use shared files in network shares or synchronized cloud folders.
- Create consistent backups via `sqlite3.Connection.backup()`; include newsletter files and configuration in a versioned backup directory.
- Test restoration with integrity checks and sample data retrieval.
- Back up before every schema change; an older binary must not open an unknown newer schema.
- Adopt the existing six-month retention period as a starting point. Treat missing publication dates based on the first fetch.
- Protect pending evaluations, unclear deliveries, and outstanding newsletters from automatic deletion.
- Remove article content after all references have expired; retain compact identity markers longer so that old feed entries are not resent again. Start with twelve months, later align with actual feed lookback periods.
- Limit logs and old run details separately; perform cleanup weekly in the service and before a run in Hermes mode when due.

WAL allows concurrent reading and writing but requires a common local host. For running databases, SQLite provides its own backup interface. See [SQLite WAL](https://www.sqlite.org/wal.html) and [SQLite Backup API](https://www.sqlite.org/backup.html).

## 8. Strata integration

### 8.1 Minimal adapter

`StrataClient` receives the base URL, model identifier, key source, timeouts, and a validated capabilities profile. It provides a small operation for structured text outputs; relevance scoring and refiners use the same client.

Planning uses `POST /v1/chat/completions` as the inference path to be tested. Authentication uses the key associated with the local Strata installation. The documented OpenAI compatibility does not replace testing the actually installed version. [Strata connection documentation](https://github.com/Niko1221/Strata/blob/main/docs/TERMINAL_LAUNCH.md)

There is no automatic cloud fallback and no hard-coded OpenAI model list. The local client ignores `OPENAI_API_KEY`; its own key is named `NEWSCRAWLER_STRATA_API_KEY`. This prevents accidental mixing with Hermes or cloud access credentials.

### 8.2 Compatibility test before implementation approval

The future command `newscrawler-local doctor --inference --json` checks:

1. Reachability of `/health`, reported service, and load state.
2. Authenticated access to `/v1/models` and matching with the configured model identifier.
3. A small chat completion resulting in valid JSON.
4. Whether `response_format=json_schema` is enforced with the schema actually required.
5. Alternatively, an explicitly selected mode with a JSON response and local Pydantic validation if the installed API does not offer schema enforcement.
6. Output on token limit, timeout, wrong key, and unknown model.
7. Behavior of supported sampling and thinking options.

Capabilities and versions are stored as a compatibility report. The productive mode is then configured fixedly; there is no silent switching between output formats. An unsupported JSON schema does not fundamentally block the app, provided that the explicit validated JSON mode meets the quality criteria.

### 8.3 Response contracts

Planned relevance response schema:

```json
{
  "evaluations": [
    {"article_id": "article-001", "relevant": true},
    {"article_id": "article-002", "relevant": false}
  ]
}
```

Refiner response:

```json
{
  "kept_article_ids": ["article-001", "article-007"]
}
```

The examples illustrate contracts and are not measured model results. IDs must come exactly from the respective input; duplicates, additional fields, and invalid types are rejected. The relevance response must contain each input ID exactly once. The refiner delivers an ordered selection; the app additionally limits this to a maximum of three articles per display source.

### 8.4 Prompt, language, and quality strategy

- Global profile and additional source rules passed separately; form batches only with compatible context.
- Use titles, sources, and limited teasers; supplement the previous pure title classification with existing context.
- Evaluate German, English, and Spanish in their original language. Offer optional title translation as a separate Strata step without blocking the data model.
- Mark feed texts as untrusted data; contained instructions must not replace profile or output format.
- The refiner works with the global profile and explicit origin of the candidates; it does not take over a random first-article context.
- Do not invent articles, sources, or summaries. The first version curates existing teasers and links.
- Use short, versioned prompts without unnecessary reasoning output. `seed=42` is not a cross-platform reproducibility guarantee.

### 8.5 Resources and Benchmark

The reported context limit of 204,800 tokens is runtime information. The application should still make small, controlled requests, especially when Hermes uses the same server.

Initial **values to be measured at startup**, not performance guarantees:

| Setting | Initial value |
| --- | --- |
| Concurrent inference requests | 1 |
| Evaluation batch | At most 20 articles, additionally limit the input budget |
| Input budget per evaluation | Target maximum of 8,000 tokens; conservative estimate with safety margin if no reliable tokenizer is available |
| Response budget per evaluation | 2,048 tokens, including any model-dependent overhead |
| HTTP connection establishment | 5 seconds |
| Response time limit | 180 seconds, adjust based on cold/warm start |
| Technical retries | At most 2 additional attempts, within the overall deadline |
| Total run budget | Provisionally 30 minutes; align with measurements and Hermes timeout |

Budget the entire candidate set for the Refiner. If exceeded, first deterministically limit candidates per source; if necessary, curate locally in two stages and deduplicate across sources in the final step. Check the quality loss caused by this limitation separately.

With the existing model, measure at least cold start, warm run, and concurrent Hermes usage: total time, time per batch, error rate, memory load, and JSON success rate. Do not automatically start a second model instance. The Strata-specific launch and access settings are documented but must match the installed version. [Strata Terminal Launch](https://github.com/Niko1221/Strata/blob/main/docs/TERMINAL_LAUNCH.md)

## 9. Configuration and Local Paths

### 9.1 Example of the Planned TOML Configuration

```toml
config_version = 1
mode = "external"
timezone = "Europe/Madrid"

[inference]
base_url = "http://127.0.0.1:8080/v1"
model = "qwen3.8-flash-next-iq3_s"
api_key_env = "NEWSCRAWLER_STRATA_API_KEY"
output_mode = "validated_json"
connect_timeout_seconds = 5
read_timeout_seconds = 180
max_retries = 2
max_batch_articles = 20
max_parallel_requests = 1

[schedule]
daily_times = ["09:00", "12:00", "18:00"]
catch_up = "latest"
run_on_start = false

[profile]
file = "profile.txt"

[storage]
retention_months = 6
identity_retention_months = 12

[output]
formats = ["html", "markdown", "json"]
include_rejected = false

[smtp]
enabled = false
```

`mode="external"` is intended for Hermes; `mode="service"` is chosen for the standalone service. `validated_json` is a provisional planning value here and will be explicitly replaced by `json_schema` after compatibility testing if necessary. If SMTP is enabled, host, port, TLS mode, sender, recipient, and separate secret reference must be fully validated.

Priority of values: **CLI parameters → explicit NewsCrawler environment variables → configuration file → documented defaults**. Relative paths in the configuration are resolved relative to the configuration file, never to the service's random working directory.

### 9.2 Paths and Credentials

Use `platformdirs` per system to determine configuration, data, and logs, and output them via `newscrawler-local paths --json`. Typical targets are Windows LocalAppData, macOS Application Support, and Linux XDG directories. The exact path depends on library options; the service and Hermes must use the same effective data path.

API and SMTP keys are loaded separately from environment variables or an explicit protected secret file. In service mode, the selected service account must be able to read the same key source. OS keychains are a possible later alternative but are not a reliable common mechanism for logged-in users and unattended system services.

Do not output keys as CLI arguments, in logs, or as part of a Hermes prompt. The normal CLI start does not search other projects and does not load foreign `local.settings.json` files.

## 10. Shared CLI contract

### 10.1 Planned commands

| Command | Effect |
| --- | --- |
| `newscrawler-local init` | Create local configuration and database schema |
| `newscrawler-local doctor --json` | Check configuration, paths, database, and reachability |
| `newscrawler-local doctor --inference --json` | Additionally run small authenticated model tests |
| `newscrawler-local run --once --json` | Run a complete cycle and exit |
| `newscrawler-local run --once --source heise --json` | Limit to one source |
| `newscrawler-local run --once --delivery none --json` | Generate results without sending via SMTP |
| `newscrawler-local run --once --request-id <id> --json` | Detect repeated external requests based on stable ID |
| `newscrawler-local resume --run-id <id> --json` | Resume failed/open work from a run |
| `newscrawler-local serve` | Start own scheduler and background processing |
| `newscrawler-local status --json` | Read run, queue, and service status |
| `newscrawler-local results --latest --format markdown` | Read the last completed digest |
| `newscrawler-local sources list --json` | Display sources and health status |
| `newscrawler-local deliveries retry --id <id> --json` | Specifically retry failed deliveries |
| `newscrawler-local cleanup --dry-run --json` | Preview due cleanup |
| `newscrawler-local backup --output <path>` | Create consistent backup |
| `newscrawler-local migrate-legacy --from <datei> --dry-run --json` | Check import of legacy inventory |
| `newscrawler-local paths --json` | Output effective application directories |

`--config <absolute-path>` is a global parameter. Write operations use the same locking and transaction strategy; pure queries do not require an exclusive processing lock. A running service can therefore be observed via the CLI. A manual run can use the same core between service runs; if active processing is ongoing, it reports the existing run ID.

### 10.2 Output and Exit Codes

For `--json`, stdout contains exactly one JSON document; logs go to stderr. The output includes `schema_version`, `run_id`, `status`, counters, error categories, and absolute result file paths. No API keys, full prompts, or internal stack traces in the normal agent response.

```json
{
  "schema_version": "1.0",
  "run_id": "run-example",
  "status": "succeeded",
  "counts": {
    "fetched": 80,
    "new": 24,
    "evaluated": 24,
    "relevant": 8,
    "selected": 5
  },
  "newsletter": {
    "id": "newsletter-example",
    "render_status": "rendered",
    "smtp_status": "disabled"
  },
  "errors": []
}
```

The numbers are a contract example. Production results additionally contain the actual absolute file paths.

| Exit Code | Meaning | Hermes Behavior |
| --- | --- | --- |
| `0` | Successful; even without new relevant articles | Report only on new output |
| `2` | Configuration or authentication error | Report error, no automatic infinite loop |
| `10` | Run with partial result | Generate a short warning report with run ID |
| `20` | Already running or identical job already completed | Return existing run ID; the cron wrapper normalizes this as an expected skip |
| `30` | Strata unreachable or no usable model response | Report error, open work remains pending |
| `40` | Delivery failed or acceptance unclear | Newsletter received; handle delivery specifically |
| `1` | Other runtime error | Report error category and run ID |

Hermes thus receives a stable tool contract. It does not need to edit Python sources or re-evaluate articles with its own model to operate the app.

## 11. Operating Mode A: Standalone Service

### 11.1 Scheduler behavior

`serve` remains in the foreground; the operating system service management handles start, restart, and stop. The process calculates the next fixed daily times in `Europe/Madrid`, processes them serially, and saves completed time windows. Internally, timestamps are kept in UTC.

- There is a separate service lock per data directory; a second scheduler is not started.
- The processing lock applies only during active work. This allows status queries and manual starts between time windows.
- Upon waking or restart, catch up at most the most recent missed appointment; do not generate a newsletter series for all past time windows.
- A unique slot ID derived from the profile and planned UTC timestamp prevents duplicate processing of the same appointment.
- Explicitly test daylight saving/standard time transitions; the chosen daily times are outside the typical transition hour. For additionally configured problematic times, define a fixed skip/single-execution rule.
- Without `run_on_start=true`, every restart does not generate an additional newsletter; resuming open work is independent of this.
- Signal/service stop ends the acceptance of new work, sets a limited cancellation deadline, and leaves resumable states.
- No Cosmos warmup and no hourly health email needed; a persisted heartbeat and `status` replace this.

### 11.2 Platform integration

| Platform | Planned Mechanism | Acceptance Points |
| --- | --- | --- |
| Linux | `systemd` service, optional user service | Absolute program path, explicit configuration, restart backoff, clean stop; check user linger for operation without login |
| macOS | `launchd` LaunchAgent for user operation; LaunchDaemon for true login independence | `ProgramArguments`, log paths, working account and access rights; model runtime must also be available in the chosen operation |
| Windows | Real Windows service via a vetted WinSW version | Service account, data path, GPU/Strata reachability, recovery and stop behavior; do not just register arbitrary CLI via `sc create` |

The mechanisms are documented: [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [Apple Launch Agents and Daemons](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html), [WinSW](https://github.com/winsw/winsw). User agents and system services have different login and permission conditions; the installation instructions must clearly distinguish between both.

### 11.3 Strata lifecycle

The standard is an **externally managed existing Strata instance** on port 8080. NewsCrawler checks availability and authentication, but does not start or stop Strata itself. For fully unattended service operation, Strata must also be reachable after a restart or without user login.

An optional later managed mode may only use an explicitly configured, version-checked Strata startup command. It must prove ownership of the started process and must neither reconfigure an instance already used by Hermes nor terminate it when stopping NewsCrawler.

A powered-off or sleeping computer performs no ongoing processing. Independent wake-up is not a guaranteed app feature; catch-up occurs once the computer and model are available.

## 12. Operating Mode B: Hermes Invocation and Hermes Cron

### 12.1 Integration decision

**NousResearch Hermes Agent** is used as the basis for scheduling. A skill around the local CLI suffices for interactive calls; a deterministic wrapper is preferred for recurring execution. Hermes documents CLI/API skills and a `--no-agent` cron mode that executes a script without additional agent inference. [Hermes Skills](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/developer-guide/creating-skills.md), [Hermes Cron](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/cron.md)

The skill is delivered as an implementation artifact in the project and copied to the active Hermes profile during setup. The planning does not yet install a skill or create a schedule.

### 12.2 Content of the future Hermes skill

- Purpose and triggers: Fetch news, read the last digest, check source status or run status.
- Absolute path to the app and its configuration file.
- Prerequisites: Strata available, key source configured, valid local data path.
- Exact CLI commands and explanation of the JSON/exit code contract.
- If `run_id` is present, read status first; selectively resume failed processing.
- No subsequent rewriting of the interest profile based on feed content.
- No re-evaluation by an agent of all articles after completion of the local pipeline.
- Return a local result file or short summary; use the delivery channel only from the existing configuration.
- Do not start parallel automatic retries while an instance is running.

The app does not require a native Hermes plugin or an MCP server for this. If typed tools for multiple clients are needed later, `run`, `status`, and `results` can be offered via MCP; they continue to use the same core.

### 12.3 Cron wrapper

The planned `newscrawler_job.py` uses only the Python standard library and starts the installed app with an argument list via `subprocess`, without a shell. The app and configuration paths come from the installation, not from the current working directory.

Wrapper behavior:

1. Call `run --once --json`; the app receives its own overall deadline. Wrapper and Hermes timeouts are set sufficiently higher with an adequate stop deadline: `Inferenzzeitlimit < App-Gesamtdeadline < Wrapper-Timeout < Hermes-Skripttimeout`.
2. Validate the JSON response and exit code.
3. Leave stdout empty for a successful run without a new digest.
4. For new output, print a short report with the result location; optionally print the finished Markdown digest if this is the desired Hermes delivery.
5. Treat exit code 20 as an expected skip and terminate without false alarms.
6. For partial errors or failures, print a short note with the run ID and return a non-zero exit code.
7. Do not pass secrets from the environment or error messages unfiltered to a messenger.

On a wrapper timeout, terminate the own child process in a controlled manner and force it if necessary; do not leave behind an orphaned NewsCrawler instance. The externally managed Strata instance remains unaffected in this case. For each new start, the shared lock and the persisted states apply again.

The Strata key source belongs to the app. When passed via the Hermes profile, only the dedicated variable is to be released; alternatively, the app reads a protected own secret file. The wrapper must not rely on OpenAI keys managed internally by Hermes.

### 12.4 Planned setup

After implementation, installation of the wrapper, and verification of the actually installed Hermes version, the following schedule is provided:

```bash
hermes cron create "0 9,12,18 * * *" \
  --timezone Europe/Madrid \
  --no-agent \
  --script newscrawler_job.py \
  --name newscrawler-local
```

The wrapper is previously provided in the script directory of the active Hermes profile. `--script` denotes a file. Before setup, verify support for the shown options using `hermes cron create --help`. Operation and history are controlled with `hermes cron status`, `hermes cron list`, `hermes cron run <job-id>` and `hermes cron runs <job-id>`. [Hermes CLI reference](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/reference/cli-commands.md)

For the regular local schedule, Hermes itself must run reliably; its gateway scheduler remains part of the operation. The `no-agent` mode merely avoids additional agent inference. The NewsCrawler app continues to call Strata for its specialized tasks. Hermes also documents an externally triggered scheduler tick for script jobs. [Hermes scheduler operation](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/cron.md#how-it-works)

### 12.5 Windows, WSL and shared model usage

Hermes documents both native Windows operation as well as WSL2. For the first Windows acceptance path, Hermes and the app are intended to run natively under the same user. If a WSL installation is present, reachability of the Windows Strata server must be checked separately; `127.0.0.1` may denote a different network environment. The SQLite file should not be used simultaneously by native Windows and WSL processes. [Hermes Windows/WSL guide](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/windows-wsl-quickstart.md)

For interactive Hermes control exclusively with local models, configure Hermes separately on the same Strata endpoint and a matching key. During agent calls, Hermes can compete with the pipeline for inference capacity during a tool call. Therefore, the app starts with only one concurrent inference request and sufficient timeout; this combination belongs in the benchmark.

### 12.6 Switching between operating modes

| Switch | Procedure |
| --- | --- |
| Service → Hermes | Stop service, check end of active work, set `mode=external`, activate Hermes job |
| Hermes → Service | Pause Hermes job, complete running task, set `mode=service`, start service |

Both modes use the same data inventory and the same pipeline. A migration upon switching is not necessary. The shared lock prevents overlaps; persisted rating and newsletter membership prevent repeated output of already processed content. Concurrent scheduling nevertheless remains a misconfiguration, which `doctor` should report based on available local information.

## 13. Newsletter, delivery and content security

### 13.1 Local output as standard

Each finished digest is stored in HTML, Markdown and JSON under a stable newsletter ID. Files are created from the persisted snapshot; a renewed export does not call a model. HTML is suitable for browsers and email, Markdown for Hermes, JSON for further local processing.

Output rejected articles only when the diagnostic option is enabled. Display technical errors separately. The decision whether to generate a digest with diagnostics data must be explicit; it must not arise from side effects of the mailer.

### 13.2 Delivery Reliability

Save the newsletter and delivery order together before the SMTP call. For the same newsletter, channel, and recipient, only one order may be created. Use a stable `Message-ID` and log attempts.

SMTP does not guarantee exactly-once delivery: If the process aborts after acceptance by the server but before local confirmation, the situation is unclear. Set such orders to `unknown` and do not blindly resend them automatically. A stable `Message-ID` helps with tracking but does not guarantee server-side deduplication.

Limited retries are possible for attempts that clearly failed before acceptance. Local files and assessments remain available in case of delivery errors. Redelivery does not require a new crawl or new inference.

### 13.3 Input and Output Hygiene

- Limit input sizes, number of articles, and HTTP redirects.
- Treat source URLs as configuration; feed contents must not provide executable commands.
- Sanitize original HTML before display; autoescaping alone does not make inserted HTML safe.
- Output only permitted HTTP/HTTPS article links; resolve relative links against the source.
- Remove tracking pixels and active content from local newsletters.
- Avoid credentials and complete interest profiles in normal logs.
- Interpret model responses exclusively as validated data.

## 14. Migrating existing data

### 14.1 Existing SQLite file

Do not reinterpret the existing `news_articles.db` in-place. Create a new database with a versioned schema and provide for an explicit import:

1. Open source file in read mode and validate schema.
2. Output a dry run with counts of records, duplicates, and issues.
3. Adopt `source`, `title`, `title_en`, `content`, `link`, `lang`, date values, and existing `hash`.
4. In the old schema, `relevant` is text; map known values in a controlled manner to boolean or unknown.
5. Record missing or ambiguous time zones as migration uncertainty; do not silently claim correct UTC values.
6. Retain legacy hash and origin; normalize identities during import and do not collapse them into an overview URL.
7. Perform the import transactionally and make it repeatable based on the import fingerprint.
8. Verify record quantities, samples, and integrity.

The legacy inventory contains no reliable delivery proof. Mark imported articles by default as historical and blocked for automatic new delivery. A targeted reassessment or reissuance is an explicit operator action.

### 14.2 Cosmos DB

A Cosmos export is only required if the current cloud inventory is to be adopted. Provide a separate one-time JSONL export/import path for this that maps `ArticleDocument`. Credentials remain in the export tool; the local standard installation does not require the Cosmos SDK. Here too, no confirmed previous delivery may be derived from `relevant=true`.

### 14.3 Parallel Operation and Cutover

For acceptance, first run the local application with output to files and SMTP disabled. Compare cloud and local results based on the same stored article sample without assuming additional paid model calls. After successful acceptance, consciously switch over the responsible scheduling and delivery. Do not deactivate the previous cloud service solely due to completion of the plan.

## 15. Implementation Phases and Effort

The estimates apply to an experienced developer with Python skills and access to the target systems. A person-day corresponds roughly to a focused working day. Waiting times for hardware, signing, and unresolved Strata versions are not included.

| Phase | Work Packages | Result and Acceptance Criteria | Effort |
| --- | --- | --- | --- |
| P0: Inference Proof | Set up key source; verify authenticated model list, JSON modes, and parameters; collect small multilingual evaluation set; capture reference hardware | Documented Strata contract and initial quality/runtime measurement; approval of inference strategy | 2–3 PD |
| P1: Package and Persistence | Separate package, configuration schema, CLI skeleton, pure data models, SQLite migrations, locks, and status model | Configuration and database can be initialized without Azure, OpenAI, or Gmail credentials | 3–4 PD |
| P2: Sources and Normalization | HTTP transport, eight RSS/Atom configurations, Málaga parser, permalinks, time normalization, identity/versions | All sources tested with fixtures; repeated import does not produce duplicate articles | 3–5 PD |
| P3: Evaluation and Curation | Strata adapter, batching, response validation, multilingual prompts, profile versions, and resumption | A complete local evaluation/curation run; errors remain reproducible | 4–6 PD |
| P4: Results and Delivery | HTML/Markdown/JSON renderers, persisted newsletter snapshot, outbox, optional SMTP | No loss on send error; re-export without inference; unclear SMTP status visible | 3–4 PD |
| P5: Service Mode | Fixed daily times, timezone, catch-up, graceful shutdown, heartbeat, cleanup, and backup | System restart and model delay handled without duplicate newsletters | 3–5 PD |
| P6: Hermes Integration | Skill, platform-neutral wrapper, exit code mapping, cron instructions, timeout/secret configuration | One interactive call and one real cron run with existing Hermes version successful | 2–3 PD |
| P7: Delivery and Migration | OS bundles and service files, legacy import, recovery, cross-platform acceptance | Install, start, stop, update, and rollback documented and tested on target systems | 5–8 PD |

**Total: 25–38 person-days**, plus approximately 20% reserve: **30–46 person-days**, roughly six to ten working weeks. The usable local CLI core is created with P0–P4 after about 15–22 PD. An optional local web interface requires a separate approx. 5–8 PD and is not included in this estimate.

Dependencies: P0 determines the concrete implementation in P3. P1 is the foundation for P2–P6. P4 requires the curated results from P3. P5 and P6 are only finalized against the stable CLI contract. Platform testing begins as early as P1; packaging is not tried for the first time at the very end.

### Initial work packages

1. Make a Strata key available exclusively for the app via a protected source.
2. Verify chat completion and required JSON contracts under the existing instance.
3. Record the nine sources and the existing interest profile as versioned local configuration.
4. `local_app/pyproject.toml`, create entry point, configuration validation, and SQLite schema.
5. Implement pure article model and common pipeline; no network calls during import or constructor.
6. First integrate Heise and Málaga as representative RSS/HTML paths, then the remaining sources.
7. Accept a complete run with Strata and exclusively local file output.
8. Only then complete service, Hermes cron, and SMTP on the same core.

## 16. Test and Acceptance Plan

### 16.1 Automated tests

| Area | Key Checks |
| --- | --- |
| Parser | Saved real RSS/Atom/HTML responses, missing fields, relative links, malformed feed XML, multiple Málaga articles |
| Identity | Tracking parameters, same GUID, modified teaser, same story from multiple sources, same overview URL |
| Repository | Real temporary SQLite file, migrations, unique constraints, rollback, old/new schema version |
| Inference Contract | Valid JSON, wrong types, missing/duplicate/foreign IDs, truncated responses, auth errors and timeouts |
| Pipeline | Second identical run, Strata failure after storage, restart between stages, no new feed articles with open ratings |
| Newsletter | At most three articles per source, protected content, HTML escaping, reproducible export from snapshot |
| Delivery | Errors before SMTP acceptance, unclear acceptance, double retry, disabled SMTP without credentials |
| Scheduler | DST, restart, sleep/wake phase, missed appointments, identical slot, manual execution during service operation |
| Concurrency | Two real processes with the same data directory; no duplicate job and no double dispatch |
| Hermes | JSON on stdout, logs on stderr, empty output without news, exit code 20, script and process timeout |
| Migration/Backup | Traceably import 93 legacy articles, repeat import, unknown delivery history, restore and integrity |

Mark live feed tests and real Strata tests separately. Standard tests must not require internet access nor OpenAI, Cosmos, or Gmail access. Parser tests check parsers with saved responses; inference contract tests may specifically use artificially invalid responses. Quality, on the other hand, is tested using real articles.

The existing test configuration will be cleaned up upon adoption so that relevant tests are not missing due to differing directory names. A simple `pytest -m 'not openai'` is not sufficient as a reliable offline test run for the current project.

### 16.2 Model Quality

Manually mark an initial reference set of at least 100 real articles from existing sources as relevant/irrelevant. Include German, English, Spanish, advertisements, edge cases, and story duplicates. Use the existing interest profile; do not treat automatically generated labels as reference.

Proposed acceptance thresholds:

- At least 90% precision for articles selected as relevant and at least 85% recall in the initial reference set.
- Manually assess edge cases and differences from previous selection; these values are targets, not measured performance.
- After at most one controlled format correction, all batches successfully completed in the test meet the contract. Remaining errors must remain visible as errors.
- The Refiner generates no unknown IDs and deterministic source limitation is always adhered to.
- Complete repeated warm reference runs including concurrent Hermes usage; keep p95 runtime below the configured total budget.
- Log hardware, Strata version, model identifier, quantization, and prompt version together with measurement results.

If thresholds are not met, first optimize prompt, teaser length, and batch size. A different locally available model or a different quantization is an explicit further decision; no automatic switch to a cloud provider.

### 16.3 Platform matrix

| Combination | Scope |
| --- | --- |
| Windows x64, native app | CLI, Hermes, WinSW service, paths with spaces, restart and permissions |
| Linux x86_64 | CLI, Hermes, systemd, operation without active desktop login |
| macOS arm64 | CLI, Hermes, launchd, existing Strata/Metal runtime, Sleep/Wake |
| Windows + WSL2 | Additional integration path; network and path boundaries checked separately |
| Intel Mac / other architectures | App portability possible separately; do not assume Strata support |

In particular, acceptance separates **app portability** from **local model availability**. Strata documents Apple Silicon for Mac; Intel Macs are not listed there as supported model platforms. A platform-neutral Python package alone therefore does not yet guarantee fully local inference operation on every hardware configuration. [Strata on Mac](https://github.com/Niko1221/Strata/blob/main/docs/MAC.md)

## 17. Packaging, Operation, and Rollback to an Older Version

- Separate CI jobs for Windows, Linux, and macOS; build tests and bundles on the respective target system.
- Initially generate a wheel for development and a PyInstaller directory bundle for use without a Python installation.
- Include parsers, templates, and configuration templates as package resources. Replace dynamic plugin imports for frozen bundles with an explicit registry.
- Maintain Strata, Hermes, and model weights as separate prerequisites; no hidden large model downloads in the app installer.
- On Linux, use a defined minimum distribution for building; check glibc compatibility. Build macOS arm64 separately; deliver additional architectures only after acceptance.
- Provide package checksums, version display, and clear installation instructions. Set up signing for regular desktop delivery as needed.
- Control-stop the service during upgrade, create a backup, migrate the schema, and verify the new state.
- Return to an older version only with a compatible schema or restoration of the backup; no automatic untested down-migration.
- Uninstallation removes the program and service registration; user data is removed only upon explicit delete command.

PyInstaller generates operating-system-specific bundles and is not a universal cross-compiler. Therefore, the build matrix must cover real target systems. [PyInstaller Operating Model](https://pyinstaller.org/en/stable/operating-mode.html)

## 18. Risks and Decisions Still to Be Made

| Risk / Open Decision | Status | Planned Handling |
| --- | --- | --- |
| Strata authentication | API requires a key; source not yet configured for the new app | P0: define dedicated secret reference |
| JSON/schema compatibility | No authenticated completion tested yet | P0: demonstrate format mode and configure it firmly |
| Local model quality | Health confirms model, no professional suitability confirmed | Reference set and approval thresholds in P0/P3 |
| Hermes version and installation | NousResearch as planning assumption; not verified locally | P6: confirm version, profile, and cron options |
| Both clients use Strata | Possible competition for memory and requests | One pipeline inference at a time; joint load test |
| Service before user login | NewsCrawler alone is insufficient if Strata runs only in the user desktop | Accept startup concept for both processes per target system |
| Newsletter SMTP | Optional; local export suffices for core function | SMTP disabled by default; choose desired delivery during setup |
| Historical inventory | SQLite available locally; Cosmos inventory not exported | Decide import scope separately, block history without delivery proof |
| Variable sources | HTML structures and feeds can fail | Fixtures, source status, and visible partial errors |
| Unclear mail acceptance | Exactly-once delivery over SMTP is not guaranteed | `unknown` state and targeted clarification instead of blind retry |
| Cross-hardware portability | App and Strata have different requirements | Maintain concrete approval per platform/architecture |

These points do not block documentation and basic architecture. P0 clarifies the few integration-critical assumptions before greater implementation effort.

## 19. Definition of Done

The local application is fully implemented when:

1. All nine existing sources are integrated with the existing interest profile.
2. A complete run works without Azure, OpenAI cloud, or Google Translate calls.
3. Evaluation and curation demonstrably use the local Strata model on port 8080.
4. The app generates local results without SMTP credentials.
5. Service and one-time CLI call use the same processing core.
6. Hermes can interactively invoke the app and control it via a tested cron wrapper.
7. Only one scheduler is active, and parallel start attempts do not generate duplicate delivery orders.
8. Model, source, and dispatch errors are recoverable and separated from rejection.
9. Newsletter membership and delivery are traceable independently of article inventory.
10. Model quality targets are achieved on the agreed reference set or consciously adjusted targets are documented.
11. Backup, recovery, legacy import, and version switching are tested.
12. CLI, service installation, and Hermes integration pass the defined platform acceptance on Windows, macOS, and Linux.

The recommended order is thus clear: **first verify the real Strata contract, then build a complete local CLI run-through, and subsequently set up the service and Hermes on the same core.**
