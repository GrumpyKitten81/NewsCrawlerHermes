# NewsCrawlerHermes

**An agent-first application for building personal news digests.**

This repository is an entry point and working codebase for AI agents, rather than
a tool people are expected to operate or extend by hand. An agent reads the
repository instructions, configures sources, runs the application and implements
new source plugins. People provide goals, reading preferences and explicit
approvals for cloud use, scheduling and delivery.

Start with [AGENTS.md](AGENTS.md), then follow the
[agent onboarding workflow](docs/ONBOARDING.md).

NewsCrawlerHermes grew out of an earlier Azure-based NewsCrawler project and
continues its idea as a local application: collect news, select it against your
interest profile, and assemble a newsletter.

## Your sources are the centre of the project

The core is a plugin system for news sources. RSS and Atom feeds and static web
pages are configured, not coded; for unusual formats you add your own Python
parser plugin. Fetching, storage and newsletter assembly run in one shared
application core. Adding sources never means restructuring the application per
publisher.

No news publishers are preconfigured. You choose sources, the interest profile
and rules; personal settings and plugins stay local.

## From article to newsletter

The app collects articles from your sources and evaluates them with a local
OpenAI-compatible language model — Strata by default, or Ollama and LM Studio
(`require_api_key = false`). OpenRouter is available as an explicitly enabled
cloud alternative. The result is a personalised newsletter with
original titles and source links, available as HTML, Markdown or JSON, and
optionally by e-mail. Processing runs manually, as a service, or through
Hermes Agent. There is no automatic cloud fallback: inference happens only
against the endpoint you configured, and e-mail delivery stays disabled until
you enable it explicitly.

## Fastest start: hand it to Hermes

Clone the repository, then tell Hermes Agent what to do — no manual CLI use,
no TOML editing, no cron registration:

```text
Set up NewsCrawlerHermes from this checkout: <path-to-checkout>.
Install it, ask me only what you must know (sources or topics, schedule,
time zone), validate one real run, then create a recurring news-digest job.
Keep delivery local unless I explicitly agree to e-mail.
```

Hermes follows [docs/ONBOARDING.md](docs/ONBOARDING.md) (the authoritative
workflow), verifies state with a machine-readable preflight, installs the app
and its Hermes skill, configures inference and sources with you, runs a
validated end-to-end test, and only then schedules the job. The full
step-by-step guide with an example report is
[docs/QUICKSTART.md](docs/QUICKSTART.md).

Want to see output before configuring anything? A synthetic sample newsletter
(same renderer as production, offline and reproducible) lives in
[examples/sample_digest/](examples/sample_digest/); opt-in example feeds in
[examples/sources.optin.toml](examples/sources.optin.toml).

## Documentation

- [Quickstart](docs/QUICKSTART.md) — agent-first start and manual fallback
- [Runbook](docs/RUNBOOK.md) — installation, configuration, operations
- [Sources and plugins](docs/SOURCES.md) — add feeds, pages and parsers
- [Examples and sample newsletter](docs/SAMPLE.md) · [Onboarding workflow](docs/ONBOARDING.md)
- [Architecture](docs/ARCHITECTURE.md) and the [original concept](docs/concept/IMPLEMENTATION_PLAN_LOCAL_APP.md)
- [Hermes integration](integrations/hermes/README.md) and [delivery packaging](packaging/README.md)
- [Tests](docs/TESTING.md), [validation](docs/VALIDATION.md) and [roadmap](docs/ROADMAP.md)
- [Changelog](CHANGELOG.md)

## Limitations

- Single-user, local-first: data lives in a local directory and SQLite
  database; multi-user or hosted deployments are out of scope.
- Evaluation quality depends on the selected model (local Strata, Ollama or
  LM Studio; optionally OpenRouter with explicit cloud consent).
- Scheduling: Hermes Agent (recommended, `mode = "external"`) or the built-in
  `serve` service — exactly one scheduler at a time.
- Feed availability is the publishers' decision; source failures are reported
  per source and never silently retried into other publishers.

## License and security

Licensed under the [MIT license](LICENSE). Report security issues via a
[GitHub issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new);
handling of private data is documented in [SECURITY.md](SECURITY.md).
