# Validation report

As of December 5, 2026: macOS arm64, Python 3.12.14, application 0.2.0.
The following evidence applies to this local development environment.

## Automated checks

- 93 successful offline tests including real SQLite files, real process locks,
  service start/stop, DST, resumption, SMTP states, export, and backup/restore.
- Ruff lint/format, mypy strict, and package build.
- Wheel with locked runtime dependencies installed in a new environment;
  console command and initialization outside the checkout directory verified.
- PyInstaller directory bundle built on this Mac; version, configuration,
  profile, timezone data, and SQL migrations outside the checkout verified.
  Additionally, authenticated Strata diagnostics and a complete
  two-article Heise run with successful newsletter export ran via the native binary.
- CI and bundle workflows as well as local documentation links checked.

The GitHub workflows were prepared but not executed on Windows/Linux from this local check.
Local successes do not replace platform approval.

## Strata and sources

The explicitly approved key source was `~/.hermes/.env`, exclusively the
entry `STRATA_API_KEY`. No key value was copied or output.
`/health`, authenticated `/v1/models`, and a structured completion were
successful with model `qwen3.8-flash-next-iq3_s`.

`validated_json` uses `response_format=json_object` plus local strict
Pydantic and ID validation. This does not confirm server-side enforced grammar.
An initial larger run with unconfigured thinking defaults showed
Strata errors. Additionally, the model did not reliably copy long database UUIDs in larger
responses. Short request IDs with exact back-mapping and the explicitly tested option `reasoning_effort="none"` eliminated these errors in the
20-article test (20 complete valid IDs, about 6.5 seconds). The database IDs
remain unchanged in this process. No silent parameter removal and no cloud fallback.

## Model backends: LM Studio and Ollama

LM Studio (localhost:1234, model `qwen/qwen3.5-9b`) was actually validated:
`doctor --inference` (reachability via `/v1/models` fallback, model presence,
structured probe) and a complete run `run-67484d24…` with three
opt-in sources: 111 loaded, 111 evaluated, 32 relevant, 7 selected,
newsletter `newsletter-0c542105…` rendered, exit 0. This backend requires
`output_mode = "json_schema"` (it rejects `json_object` with HTTP 400 — the
error message now cites `output_mode` as a tuning knob) and stores the
generated response completely in `reasoning_content`; this is accepted only
with whole-field schema validation. Authentication: none
(`require_api_key = false`).

Ollama was installed afterwards and validated live (Homebrew, model
`llama3.2:3b`, keyless, `validated_json`): `doctor --inference` ok
(`/v1/models` fallback, model presence, structured probe). In the first
complete run, the small model did not reliably copy article IDs in batches of 20
(exit 30, errors reported per source, newsletter still rendered);
with `max_batch_articles = 5` one source remained, and a
resumption run evaluated the remaining articles error-free to completion —
completion run successful, all 111 articles evaluated, newsletter rendered,
exit 0. Core observation: small models need small batches; the
error logging/resumption strategy handles this.

Strata remains regression-tested: identical diagnosis as above with
`/health`-model evidence and structured sample under `validated_json`.

All eight RSS/Atom sources responded successfully during live retrieval. Two real entries each were stored as offline fixtures with provenance and SHA-256.
The former HTML source Málaga (HTTP 403 / unreachable) has been removed; the current state uses only the eight feeds.

A limited live run evaluated 16 real articles, selected seven, and generated
HTML, Markdown, and JSON. After a template error found during development,
the export was restored from the snapshot without re-crawling or inference.
A subsequent fresh control run successfully exported the same scope.

## Regular Data Scope

A complete retrieval stored 289 articles from the eight reachable sources.
After targeted compatibility correction, this inventory was fully processed without re-crawling: 289 evaluations, 132 relevant candidates,
nine selected articles, successful HTML/Markdown/JSON output, and exit code 0.
The processing run took approximately 113 seconds. The original technical
errors remain in the run history; open work was not discarded.

The local setup is located at `config.toml`, `profile.txt`, `data/`, and
`backups/initial-2026-12-05/`; this user data is excluded from Git.

## Legacy Inventory and Data Recovery

The existing `../NewsCrawler/news_articles.db` was checked exclusively in read-only mode
and imported into a separate test database: 93 records, 93 importable
identities, no duplicates. The original relevance distribution (40/53) remained preserved as
legacy metadata; it was not used as a human-labeled quality reference. Six uncertain date values were reported. All imports remained historical
and thus excluded from automatic new delivery.

Backup and restore of the test inventory including generated newsletter, profile, and
configuration were successful. Manipulated backups and restores into existing
targets are rejected. The original project and its database were not
changed.

## Separate approvals

- At least 100 real, manually labeled articles for precision/recall; tool:
  `scripts/evaluate_reference.py`. No reliable quality value without this set.
- Real SMTP delivery to an explicitly approved test recipient;
  the state machine was tested with fake SMTP, no mail was sent.
- Hermes Agent v0.23.5: installed version and cron options checked; wrapper and
  generator tested. The wrapper was also run directly against the configured app:
  Repeated retrieval produced no duplicate digest. No cron job was created or enabled.
- Windows/Linux bundles and real service installation; reboot, sleep/wake,
  operation before login, and parallel use of Strata by Hermes.
- Signing/notarization, defined operator contact, and external backup storage.

The local project configuration is initialized, SMTP is disabled, and no
background service or schedule has been activated. Remaining approvals are
listed separately from implementation in the [Roadmap](ROADMAP.md).

## Preparation for Public Release

MIT license and license metadata added. Security reports are made per operator decision via GitHub Issues,
exclusively with sanitized data. The former real feed fixtures have been replaced in the current state by self-created
synthetic RSS/Atom files. History remains unchanged at explicit
request; older commits still contain the earlier texts.

The remote CI revealed open SQLite connections as well as platform-dependent
test assumptions. Backup/Import now explicitly close connections; tests
use native, clearly labeled target platform paths. New remote evidence is to be checked
on the respective commit in GitHub Actions.

Dependabot warnings and automatic security updates are enabled.
CodeQL is prepared and runs with public visibility. Control Secret Scanning
and Push Protection before going into public operation on GitHub; no
paid private security products are automatically activated.
At the time of review, there were no Actions artifacts. The reviewed logs
contained runner paths and masked GitHub tokens, no recognizable plaintext keys.

## Generic source types and private parsers (2026-12-05)

This restructuring replaces the previous public provider selection with empty defaults.
The live checks described above are historical evidence; they describe
no activated sources of a new installation.

- Ruff, format check and Mypy successful; 126 standard tests under Python 3.12.14
  on macOS successful, without network access in the test process.
- RSS/Atom cases, multiple static HTML layouts, CSS validation, relative and
  unsafe links, missing fields and visible source errors checked.
- Private parsers from external directories, explicit directory configuration,
  missing files, import/parser errors, invalid returns and not executed
  disabled/unselected plugins checked. Code and selector changes reset
  HTTP validators and the evaluation fingerprint.
- Fresh initialization contains no sources. Disabled templates are
  exported; existing configurations, profiles and templates are preserved.
  `sources list` is empty, `run` and `serve` without active sources return Exit 2.
- Wheel and source distribution built. Wheel installed in a fresh environment outside the
  checkout; native macOS-arm64 application also checked outside the
  checkout. Both processed one synthetic HTML and plugin source each,
  including evaluation and digest export; repetition produced no digest.
  For this, only a temporary loopback server with invented messages and
  inference responses ran. No real source, Strata instance or SMTP delivery used.
- Package archives contain the neutral templates, no private configurations,
  profiles or `source_plugins/`. Generated local templates and standard plugins
  are excluded from Git.
- Checksums confirm unchanged local `config.toml`, `profile.txt` and the
  historical concept. The eight existing RSS sources continue to exist and
  validate against the new schema. Local databases were not changed or
  migrated by the restructuring. Málaga was not reconfigured; the Git history remained unchanged.

Windows/Linux bundles have not yet been checked locally with this restructuring.
Website support includes static HTML; JavaScript execution, pagination
and full-text retrieval are still not implemented.

## CI and data protection corrections (2026-12-06)

The CI run for `86b0d45` failed on the Ruff format check and on the
byte-exact comparison of the sample newsletter under Windows. The renderer
now explicitly writes LF line endings; the formatting deviation is corrected.
Additionally, raw HTTP-400/422 backend responses are no longer included in error messages.
The analysis of known parameter hints reads a maximum of 4096 bytes.

Locally passed Ruff, format check, Mypy and 144 offline tests including
regressions for LF bytes, cleaned backend errors and limited error reading.
Wheel and source distribution were built; examples and German README are
now also included in the source archive. Private operator files are excluded.
The installed wheel and the native macOS-arm64 bundle passed the
synthetic HTML/plugin checks outside the checkout. No live retrieval,
model call or mail sending was part of this check. The cross-platform
evidence for the resulting commit is provided by the associated GitHub CI run.

A renewed pattern-based scan of the 251 locally accessible historical
file states, together with a comparison against five local secrets,
yielded no matches.
The already documented publication points from Issue #1, in particular
the actual feed files in older commits, remain unaffected by this.
History, visibility, personal configuration, and runtime data were not changed.

The following CI run for `d7e0d5f` confirmed the repaired Windows example comparison,
but also showed code page errors in the new Hermes preflight. This now writes
JSON explicitly in UTF-8 and uses `Scripts/newscrawler-local.exe` on Windows
for detection and wrapper hints. A regression test enforces `cp1252`, uses
a Unicode path, and checks app detection. Locally, this results in 145 offline tests.

## OpenRouter-Opt-in (2026-12-06)

Hermes has an explicitly usable `OPENROUTER_API_KEY` source. A read-only
OpenRouter authentication check was successful with HTTP 200. No
key value was copied or output; the normal local app configuration remained
unchanged. The model catalog confirmed JSON/schema support for the
subsequently used model `google/gemini-3.1-flash-lite`.

`scripts/smoke_openrouter.py --allow-cloud --model google/gemini-3.1-flash-lite`
with an explicitly named Hermes key file processed a fabricated
robotics message and a neutral test profile via the real OpenRouter API:
one retrieval from a local HTTP fake, one evaluation, one relevant and
selected article, successful JSON newsletter export, Exit 0. The database
and exports were located only in a temporary directory. No real feed, no
personal profile, no SMTP, and no scheduler were used for this.
The output token limit was 256 per request; transport retries were disabled.
This confirms the technical functionality, not a domain-specific quality metric.

166 offline tests as well as Ruff, format check, and Mypy passed. Additional
contract tests check cloud opt-in, endpoint limitation, separate key sources,
schema/parameter contract, authentication/balance/model errors, HTTP 200
error responses, missing redirects/fallbacks, cache changes, and resumption
after cloud errors. Both paths use the same pipeline.

Claude and Codex are available as CLIs on this computer; a process adapter
for using them as an inference backend is not implemented. This is not
a prerequisite for the OpenRouter-limited scope of Issue #6.

Wheel, source distribution, and native macOS-arm64 bundle were built after the
refactoring. The installed wheel and bundle passed the synthetic local
HTML/plugin pipeline checks outside the checkout. Private operator files
are not included in the source archive. Also, the new/changed files yielded
no matches when compared exactly against the known local secrets.

## English-only agent-first application (2026-12-07)

The maintained repository now uses English throughout documentation, CLI help,
application diagnostics, profile examples, source examples and newsletter chrome.
The README and AGENTS entry point identify the project as an agent-first
application: AI agents operate and extend the codebase; people supply goals,
preferences and explicit approvals. The separate German README was removed.

The historical concept was translated and renamed to
`concept/IMPLEMENTATION_PLAN_LOCAL_APP.md`; its original remains in Git history.
The translation preserves historical plans and observations rather than presenting
them as implemented capabilities. Local inference assisted the translation; no
repository text was sent to a cloud translation service. Documentation links and
heading anchors were checked, followed by residual-language scans and review.

The synthetic sample articles and generated HTML/Markdown/JSON newsletter are
English. The obsolete German screenshot was removed. Source templates remain
inactive by default; existing operator configuration, private profiles, databases
and plugins were not rewritten. Multilingual article ingestion still preserves
original source content; English-only project text does not force translation of
an operator's articles or private data.

Ruff, format verification, Mypy and all 166 offline tests passed. Code structure
was compared before and after the string translations; imports, control flow and
persistence contracts were preserved. The sample fixture test additionally checks
English language metadata. Wheel and source distribution were built, and the
source archive excludes the retired German README, concept filename and screenshot
as well as private operator files. Final package and CI results belong to the
corresponding commit's verification records.

The final installed wheel and native macOS-arm64 bundle also passed the synthetic
HTML/plugin checks outside the checkout. The updated files were compared against
known local secret values without any matches. No private operator files were
staged or included in the source archive.
