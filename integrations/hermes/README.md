# Hermes integration

`newscrawler-local/SKILL.md` is the interactive CLI skill; `newscrawler_job.py` is
a standalone standard library wrapper for deterministic script jobs.
Hermes starts the app, Strata evaluates the articles within the app.

Tested local command interface: Hermes Agent v0.23.5. A schedule is neither
activated by `init` nor by the generator.

## Interactive and as a script

Copy the skill into the active Hermes profile under `skills/newscrawler-local/SKILL.md`
and provide the absolute installation/configuration paths.
Set `mode="external"`, stop any running app service.

```sh
python integrations/hermes/newscrawler_job.py --app /absolute/path/newscrawler-local --config /absolute/path/config.toml
```

The wrapper optionally accepts a stable `--request-id`. Success without a new
digest and exit code 20 remain silent. With a new digest, ID and result location appear.
Error reports contain only categories and run IDs, no unfiltered details.
Timeout terminates only the own child process including process group on POSIX.

## Prepare for Hermes-Cron

Hermes `--script` receives a script file without its own CLI arguments. Therefore, generate
a suitable file with fixed absolute app/configuration paths:

```sh
uv run --locked python scripts/render_hermes.py --app /absolute/path/newscrawler-local --config /absolute/path/config.toml --output /absolute/hermes-profile-path/scripts
```

The generated `newscrawler_job.py` uses only the Python standard library and calls
the installed app. Existing files are not overwritten.
Only consciously create a schedule after a successful manual script run:

```sh
hermes cron create "0 9,12,18 * * *" --name "Lokaler NewsCrawler" --timezone Europe/Madrid --script newscrawler_job.py --no-agent --deliver local --catch-up on
```

The options are aligned with the installed CLI help. The Hermes scheduler
must run itself. Set the Hermes script timeout via the selected wrapper deadline:
Inference 180 s < App 1800 s < Wrapper 1860 s < Hermes script timeout.
Check the actual budget value in the active Hermes profile and accept a real
cron run before unsupervised operation.

The configuration can explicitly reference `~/.hermes/.env` using the variable name
`STRATA_API_KEY`. Other Hermes/Cloud keys are not loaded.
Messenger delivery is a separate operator decision; `--deliver local`
avoids external dispatch. After switching modes, keep exactly one scheduler active.

The complete Zero-Manual procedure (the agent autonomously and idempotently sets up checkout,
configuration, validation, and cron job) is described in
[docs/ONBOARDING.md](../../docs/ONBOARDING.md); state and next steps
are provided read-only by `scripts/hermes_onboarding_check.py --json`.

For a first-run validation without own sources, the synthetic
example newsletter (`examples/sample_digest/`, instructions in
[docs/SAMPLE.md](../../docs/SAMPLE.md)) is suitable: renderers and formats are identical to
production. Opt-in example feeds from third-party providers are located in
`examples/sources.optin.toml` and are never automatically activated.
