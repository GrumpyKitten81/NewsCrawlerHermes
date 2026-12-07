# Changelog

## Unreleased

- English-only maintained documentation, CLI messages, configuration examples and
  newsletter templates. Removed the separate German README and translated the
  historical concept while retaining its original version in Git history.
- Positioned the repository as an agent-first application: AI agents are the
  intended operators and contributors, with people providing goals and approvals.
- Regenerated the synthetic sample newsletter entirely in English and replaced
  the opt-in starter feeds with English-language examples.

- OpenRouter as an explicit cloud opt-in with a dedicated key source, strict HTTPS endpoint, visible balance/API errors, and provider cache identity. The shared processing core remains intact; no automatic cloud fallback.
- Reproducible opt-in OpenRouter smoke test using exclusively synthetic data, a temporary database, and a maximum of 256 output tokens per request.

- Hermes preflight writes JSON in UTF-8 independently of the Windows codepage and detects the native CLI path on Windows (`Scripts/*.exe`).

- Windows exports use LF line endings as on Linux/macOS; the synthetic sample newsletter is thus byte-exactly reproducible across platforms.
- Backend errors for HTTP 400/422 no longer output raw response texts; the limited analysis for configuration hints remains intact.
- Source distribution includes the documented examples and maintained README.

- Local inference backends beyond Strata: optional authentication (`require_api_key = false` for Ollama/LM Studio), backend-neutral health check (`/health`, otherwise `/v1/models`), actionable errors for rejected `response_format`/`reasoning_effort` parameters, and acceptance of schema-valid `reasoning_content` responses. RUNBOOK section “Model Backends” with smoke test instructions; LM Studio and Ollama validated live (Ollama with `max_batch_articles = 5` for 3B small models; see VALIDATION).
- English README (`README.md`) and agent-first quickstart `docs/QUICKSTART.md` including a copyable Hermes prompt, sample report, and manual developer fallback.
- Zero-manual onboarding via Hermes: agent workflow `docs/ONBOARDING.md`, readable preflight `scripts/hermes_onboarding_check.py` (`--json`), `render_hermes.py --name` for named, non-overwriting wrappers.
- Sample newsletter from synthetic articles (`examples/sample_digest/`, reproducible via `scripts/generate_sample_digest.py`) and opt-in sample feeds (`examples/sources.optin.toml`); standard configuration remains source-empty.

- README focused on motivation, newsletters, and extensible sources; technical guides bundled in the Runbook.
- Provider defaults and provider-specific rules removed; sources are empty by default.
- Generic HTML extraction via CSS and explicitly configured private Python parsers.
- Neutral source templates, ignored local plugin folders, and parser fingerprints for cache invalidation.
- Individual source removal does not remove support for the respective source type.
- Existing explicit source lists and local data remain intact; no database migration required.
- Digest branding in HTML, Markdown, and SMTP subject clearly marked as NewsCrawler Hermes (local), separated from the Azure version.
- MIT license, package license metadata, and GitHub issue reporting path added.
- Real feed fixtures replaced with synthetic data at current state; history remains intact.
- SQLite connections explicitly closed during backup/import and in tests.
- User paths and service tests handled consistently across operating systems.
- CodeQL prepared for public repositories and compatibility established with the uv version used by Dependabot.

## 0.2.0 – 2026-12-05

- Local processing of the nine previous sources with individually configurable profile.
- Neutral delivered profile template; personal existing profile exclusively local.
- SQLite identities, content versions, profile/model cache, and resumable runs.
- Authenticated Strata client with budgeting and strict JSON/ID contracts.
- Persistent, secure HTML/Markdown/JSON newsletters and optional TLS SMTP outbox.
- CLI for initialization, diagnosis, processing, resumption, status, and exports.
- Scheduler with UTC slots, DST rules, catch-up, and controlled worker lifecycle.
- Historical SQLite/Cosmos JSONL import, retention, as well as backup/restore.
- Hermes skill/wrapper, service generators, and PyInstaller bundle including resources.
- Integration tests for resumption, real process locks, SMTP states, and maintenance; real feed fixtures and documented live checks.

## 0.1.0 – 2026-12-05

- Initial Python skeleton, configuration validation, CI and project documentation.
- Original concept placed unchanged under `docs/concept/`.
