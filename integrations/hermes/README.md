# Hermes-Integration

`newscrawler-local/SKILL.md` ist der interaktive CLI-Skill; `newscrawler_job.py` ist
ein eigenständiger Standardbibliotheks-Wrapper für deterministische Skriptjobs.
Hermes startet die App, Strata bewertet die Artikel innerhalb der App.

Geprüfte lokale Befehlsoberfläche: Hermes Agent v0.23.5. Ein Zeitplan wird weder
von `init` noch vom Generator aktiviert.

## Interaktiv und als Skript

Den Skill in das aktive Hermes-Profil unter `skills/newscrawler-local/SKILL.md`
kopieren und die absoluten Installations-/Konfigurationspfade bereitstellen.
`mode="external"` setzen, einen eventuell laufenden App-Service stoppen.

```sh
python integrations/hermes/newscrawler_job.py --app /absoluter/pfad/newscrawler-local --config /absoluter/pfad/config.toml
```

Der Wrapper akzeptiert optional eine stabile `--request-id`. Erfolg ohne neuen
Digest und Exit 20 bleiben still. Bei neuem Digest erscheinen ID und Ergebnisort.
Fehlerberichte enthalten nur Kategorien und Lauf-ID, keine ungefilterten Details.
Timeout beendet nur den eigenen Kindprozess samt Prozessgruppe auf POSIX.

## Für Hermes-Cron vorbereiten

Hermes `--script` erhält eine Skriptdatei ohne eigene CLI-Argumente. Deshalb mit
festen absoluten App-/Konfigurationspfaden eine passende Datei generieren:

```sh
uv run --locked python scripts/render_hermes.py --app /absoluter/pfad/newscrawler-local --config /absoluter/pfad/config.toml --output /absoluter/hermes-profilpfad/scripts
```

Die erzeugte `newscrawler_job.py` verwendet nur Python-Standardbibliothek und ruft
die installierte App auf. Vorhandene Dateien werden nicht überschrieben.
Erst nach erfolgreichem manuellem Skriptlauf bewusst einen Zeitplan anlegen:

```sh
hermes cron create "0 9,12,18 * * *" --name "Lokaler NewsCrawler" --timezone Europe/Madrid --script newscrawler_job.py --no-agent --deliver local --catch-up on
```

Die Optionen sind gegen die installierte CLI-Hilfe abgeglichen. Der Hermes-Scheduler
muss selbst laufen. Den Hermes-Skripttimeout über die gewählte Wrapperfrist setzen:
Inferenz 180 s < App 1800 s < Wrapper 1860 s < Hermes-Skripttimeout.
Den tatsächlichen Budgetwert im aktiven Hermes-Profil prüfen und einen realen
Cronlauf vor unbeaufsichtigtem Betrieb abnehmen.

Die Konfiguration kann ausdrücklich `~/.hermes/.env` mit dem Variablennamen
`STRATA_API_KEY` referenzieren. Andere Hermes-/Cloudschlüssel werden nicht geladen.
Messenger-Zustellung ist eine separate Betreiberentscheidung; `--deliver local`
vermeidet externen Versand. Nach Moduswechsel genau einen Scheduler aktiv lassen.

Der vollständige Zero-Manual-Ablauf (Agent richtet Checkout, Konfiguration,
Validierung und Cron-Job selbstständig und idempotent ein) steht in
[docs/ONBOARDING.md](../../docs/ONBOARDING.md); Zustand und nächste Schritte
liefern `scripts/hermes_onboarding_check.py --json` read-only.

Für eine first-run-Validierung ohne eigene Quellen eignet der synthetische
Beispiel-Newsletter (`examples/sample_digest/`, Anleitung in
[docs/SAMPLE.md](../../docs/SAMPLE.md)): Renderer und Formate sind identisch zur
Produktion. Opt-in-Beispielfeeds fremder Anbieter liegen in
`examples/sources.optin.toml` und werden nie automatisch scharfgeschaltet.
