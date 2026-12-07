# Testing strategy

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv run --locked pytest --cov --cov-report=term-missing
uv build
uv run --locked python scripts/check_wheel.py
```

Standard tests block the network in the test process using `pytest-socket`. Real source-
and inference tests must be activated separately; `live` is excluded by default.
HTTP fakes use `httpx.MockTransport`; parsers run against stored bytes.

| Area | Tested properties |
| --- | --- |
| Pipeline | Full run, second identical run, ID deduplication, 304 with open evaluations, profile change, refiner and export resumption |
| Repository | Real SQLite files, content versions, GUID identity, schema rejection, integrity, and orphaned runs |
| Process model | Second real process on the same lock; controlled termination of own workers on stop/timeout |
| Parser | Vendor-neutral RSS/Atom fixtures, HTML layouts and CSS selectors, RSS/Atom fallbacks, defective responses, tracking parameters, and timezone uncertainty |
| Inference | Strict types, unknown fields, foreign/missing IDs, auth errors, and limited correction attempts |
| Rendering | Title escaping, script/tracking removal, safe links, reproducible snapshot |
| SMTP | Accepted, explicitly rejected, and lost DATA response as different persisted states |
| Maintenance | Backup/restore, manipulated backup, historical idempotent import, protection of open work, and real calendar months |
| Scheduler/Hermes | DST gap and duplicate clock time, latest-only catch-up, silent empty output, exit-20 normalization, and service paths with spaces |

CI runs the offline checks on the defined Python/OS matrix. A
separate manual workflow builds and tests PyInstaller bundles per target system.
Additionally, private plugin errors, non-activated plugins, parser changes
during conditional HTTP queries, and unchanged article identities are tested. Fresh
initialization has no active sources and does not overwrite local files.

The wheel is installed in an empty environment with locked runtime dependencies
and tested outside the checkout directory. The wheel and bundle
additionally perform complete HTML and external plugin runs against a temporary
loopback test server, without internet, real model calls, or email sending.

[Validation](VALIDATION.md) separates actually executed live checks from still
necessary platform, SMTP, cron, and model quality acceptances. The accuracy goals
in the concept are not to be considered achieved without a manually labeled reference set.

## Manually labeled quality set

`scripts/evaluate_reference.py` requires at least 100 real, human-evaluated JSONL lines. Fields: `id`, `source_id`, `title`, `content`, `lang`,
`relevant` (Boolean). IDs must be unique and sources known in the configuration. Automatic alt-labels are not independent ground truth.

```sh
uv run --locked python scripts/evaluate_reference.py --config config.toml --dataset /absolute/path/reference.jsonl --output /absolute/path/benchmark.json --repeats 3
```

The tool measures relevance precision/recall, runtimes, p50/p95 using nearest rank
and records model revision, platform, and dataset hash. Few repetitions are
only initial orientation values; choose more repetitions for robust quantiles.
Story deduplication, cold/warm start, and parallel Hermes usage should be assessed separately.
