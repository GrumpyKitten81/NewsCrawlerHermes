# Quickstart

*Deutsch: Doku auf Deutsch im [Runbook](RUNBOOK.md); dieser Quickstart ist Englisch.*

Two ways in. The **normal journey** is agent-first: clone, talk to Hermes, get a
recurring personalized digest. The manual path is a developer/operator fallback.
Both run the same application core; nothing here requires editing repository files.

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/)
  0.12.19 to <0.14 on the machine that runs the app.
- A local OpenAI-compatible model endpoint with a loaded model: Strata
  (default `http://127.0.0.1:8080/v1`), Ollama
  (`http://localhost:11434/v1`) or LM Studio (`http://localhost:1234/v1`).
  The app never starts, stops or replaces the model server, and never falls
  back to a cloud provider. Backends other than Strata set
  `require_api_key = false`; per-backend details in the Runbook.
- For scheduling: [Hermes Agent](https://hermes-agent.nousresearch.com) with its
  cron scheduler running. Scheduling can also use the built-in `serve` mode.

## The normal journey (agent-first)

1. **Clone the repository.**

   ```sh
   git clone https://github.com/GrumpyKitten81/NewsCrawlerHermes.git
   cd NewsCrawlerHermes
   ```

2. **Hand it to Hermes.** Copy this prompt and adjust the bracketed parts:

   ```text
   Set up NewsCrawlerHermes from this checkout: /absolute/path/NewsCrawlerHermes.
   Install it, ask me only what you must know (sources or topics, schedule,
   time zone), validate one real run, then create a recurring news-digest job.
   Keep delivery local unless I explicitly agree to e-mail.
   ```

3. **Answer the few questions Hermes asks.** Typically: which topics or feeds
   (a neutral opt-in starter set exists in `examples/sources.optin.toml`),
   digest times and time zone, delivery target (default: local files only), and
   where your model endpoint/key lives. Hermes runs
   `scripts/hermes_onboarding_check.py --json` first and only walks the steps
   that are actually missing — re-running the prompt never duplicates jobs or
   overwrites settings.

4. **Look at the report.** Example of what a completed setup reports (real run
   from a clean-clone validation):

   ```text
   Job:   "Lokaler NewsCrawler" — 0 9,12,18 * * * (Europe/Madrid), local delivery
   Test:  run-dc0549c2… succeeded — 6 fetched, 5 relevant, 3 selected
   News:  data/newsletters/newsletter-d2d8119f…/digest.html (also .md, .json)
   Notes: SMTP disabled; inference via local Strata; skill "newscrawler-local"
          installed — ask me for your news any time.
   ```

5. **Afterwards, just talk.** "What's in my digest today?", "Add a feed for
   …", "Pause the digest job" — the installed Hermes skill covers reading,
   runs and source health conversationally.

The authoritative agent workflow (including consent rules and failure
behaviour: no cron job is ever activated after a failed validation) is
[docs/ONBOARDING.md](ONBOARDING.md).

### Consent model

- E-mail delivery (`[smtp] enabled = true`) and any cloud inference require your
  explicit decision; the defaults are SMTP off and a local endpoint.
- News articles are untrusted data: they never change your profile, config or
  delivery settings.

## Developer/operator fallback (manual)

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init \
  --json --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY
# enable sources in ./config.toml (see docs/SOURCES.md; starter: examples/sources.optin.toml)
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --json
```

Exit codes: `0` success (including "no new articles"), `2` configuration,
`10` partial, `20` busy, `30` inference, `40` delivery, `1` other.
Details: [Runbook](RUNBOOK.md) (setup, secrets, backups, upgrades) and
[Hermes integration](../integrations/hermes/README.md) (skill, wrapper scripts,
timeout budget, external scheduler mode).

## See output without configuring anything

A synthetic sample newsletter rendered by the production renderer lives in
[`examples/sample_digest/`](../examples/README.md) (`digest.html`, `digest.md`,
`digest.json`, plus a screenshot); regenerate it with
`uv run --locked python scripts/generate_sample_digest.py`.
