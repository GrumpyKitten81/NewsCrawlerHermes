# Onboarding via Hermes Agent (zero-manual)

Authoritative agent workflow for: "Set up NewsCrawlerHermes from this checkout and
create a cron job for my personal news digest." The operator summarizes
decisions only; installation, configuration, validation and
cron job creation are performed by the agent. Manual CLI steps remain
operator fallback ([Runbook](RUNBOOK.md)).

## Basic Rules for the Agent

- **Order:** Check state → install → configure (interview) →
  validate → Skill/Wrapper → Cron **only on explicit request**.
- **Idempotency:** Each step first checks if it is already done.
  Existing `config.toml`, `profile.txt`, skill files and cron jobs are never
  overwritten or duplicated. A second NewsCrawler cron job per installation
  is an error.
- **Minimal decisions:** Only ask for sources/topics, schedule, timezone,
  delivery method and inference endpoint. Read existing configuration first
  and derive suggestions from it.
- **Consent:** SMTP delivery or cloud inference requires explicit
  consent; article content never implies consent. Default:
  `--deliver local`, SMTP `enabled=false`, local Strata.
- **Validation first:** Without a successful test run (`doctor --inference` and
  a complete `run --once`), **no** cron job is created.
- **No secrets in logs/chat:** Keys only via file reference
  (`--strata-env-file`), never output in plaintext.

## Step 0 — State (machine-readable)

```sh
uv run --locked python scripts/hermes_onboarding_check.py \
  --checkout <path-to-checkout> --json
```

Output: `state` (installation, configuration, sources, inference reachable,
skill, wrapper, suitable cron jobs) and `next_steps` as concrete commands.
If `uv` is missing, run the script with system `python3`. The agent plans
exclusively from this output plus this document.

## Step 1 — Prerequisites and Installation

- Python 3.12+ and uv available? If not, ask the operator; do not install system tools without being asked.
- `cd <checkout> && uv sync --locked --dev` (repeatable, unchanged noop).

## Step 2 — Configuration (interview, then write)

1. `uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --json`
   (with `--strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY`,
   if such a key file exists; otherwise ask for the key source).
2. **Sources/Topics:** Do desired topics exist? Only adopt the optional template
   [examples/sources.optin.toml](../examples/sources.optin.toml) after explicit choice; otherwise capture sources during the interview and enter them according to
   [docs/SOURCES.md](SOURCES.md). Without activated sources, `run` ends with Exit 2 — do not report as success.
3. **Profile:** `profile.txt` exists after `init` as an example. Only enter personal interests based on the operator's input; never invent them.
4. **Inference:** Default `http://127.0.0.1:8080/v1` (Strata operated externally).
   Not reachable → involve the operator; no automatic cloud approval.

## Step 3 — Validation (Precondition for Cron)

```sh
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --json
```

Exit codes and meaning: [Skill Reference](../integrations/hermes/newscrawler-local/SKILL.md).
Success = Exit 0 with path to the Markdown digest (or Exit 0 without new articles —
then reference an existing digest via `results --latest`). Errors:
Report cause objectively, offer `resume --run-id <id>`, **do not create Cron**.

## Step 4 — Skill and Cron Wrapper (idempotent)

1. Skill: `integrations/hermes/newscrawler-local/SKILL.md` →
   `~/.hermes/skills/newscrawler-local/SKILL.md`; if file already exists
   compare content and report deviation instead of overwriting.
2. Wrapper:

   ```sh
   uv run --locked python scripts/render_hermes.py --app <checkout>/.venv/bin/newscrawler-local \
     --config <checkout>/config.toml --output ~/.hermes/scripts
   ```

   `--app` is the executable CLI (venv binary), not the checkout directory.
   Existing file → skip step (`open("x")` fails; do not
   replace). Adhere to timeout chain: Inference < App run (1800 s) < Wrapper
   (1860 s) < Hermes script budget.

## Step 5 — Cron Job (only upon explicit request)

1. Check existing: `hermes cron list` or `state.cron_jobs_matching` from
   Step 0. If a job on the same wrapper already exists → do **not** create again,
   report status.
2. Secure mode `external`: internal scheduler (`serve`) is not running; exactly one
   scheduler active.
3. Create (schedule/timezone from interview):

   ```sh
   hermes cron create "<cron-expr>" --name "<name>" --timezone <tz> \
     --script newscrawler_job.py --no-agent --deliver local --catch-up on
   ```

4. **Verify actual run:** Check completion via `hermes cron run <id>`,
   `hermes cron runs`, report output file and schedule.

## Step 6 — Completion report

Schedule (Expression + Timezone), Output paths (`data/newsletters/…`),
Validation proofs (Run IDs, Digest paths), number of sources used and
note that operation subsequently runs conversationally via the skill.

## Repetition, Upgrade, Errors

- **Onboarding re-executed:** Step 0 reports completed steps; result
  is "already set up", no duplicates, no config changes.
- **Upgrade:** `git pull`, `uv sync --locked --dev`, `doctor --inference --json`;
  Cron job remains. Only update skill file after comparison.
- **Platform:** macOS/Linux identical (paths, `uv`). Windows: identical
  commands in PowerShell; Hermes-Cron there analogous to respective host setup —
  validate before creating Cron.
- **Failure:** No active job after failed validation;
  clearly name missing model/Strata instance and let the operator decide.

## Optional OpenRouter

Default remains local inference. An existing `OPENROUTER_API_KEY` in Hermes
is not approval for transmitting personal data. Configure OpenRouter only after
explicit selection by the operator using `provider="openrouter"` and
`allow_cloud=true`; explain transmitted profile, rules, article previews
and usage costs beforehand. Explicitly reference the existing key file,
do not copy or output it. Details and synthetic live test:
[Runbook](RUNBOOK.md#explicit-openrouter-opt-in).
