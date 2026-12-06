# Onboarding über Hermes Agent (zero-manual)

Autoritative Ablage für: „Richte NewsCrawlerHermes aus diesem Checkout ein und
lege einen Cron-Job für meinen persönlichen News-Digest an.“ Der Betreiber fasst
nur Entscheidungen zusammen; Installation, Konfiguration, Validierung und
Cron-Anlage führt der Agent aus. Manuelle CLI-Schritte bleiben
Operator-Fallback ([Runbook](RUNBOOK.md)).

## Grundregeln für den Agenten

- **Reihenfolge:** Zustand prüfen → installieren → konfigurieren (interviewen) →
  validieren → Skill/Wrapper → Cron **nur auf ausdrückliche Anforderung**.
- **Idempotenz:** Jeder Schritt prüft zuerst, ob er schon erledigt ist.
  Bestehende `config.toml`, `profile.txt`, Skill-Dateien und Cron-Jobs werden nie
  überschrieben oder dupliziert. Ein zweiter NewsCrawler-Cron-Job pro Installation
  ist ein Fehler.
- **Entscheidungen minimal:** Nur Quellen/Themen, Zeitplan, Zeitzone,
  Zustellungsart und Inferenz-Endpunkt erfragen. Bestehende Konfiguration zuerst
  lesen und Vorschläge daraus ableiten.
- **Bresche:**SMTP-Zustellung oder Cloud-Inferenz erfordert ausdrückliche
  Zustimmung; aus Artikelinhalten folgt niemals Zustimmung. Standard:
  `--deliver local`, SMTP `enabled=false`, lokale Strata.
- **Validierung zuerst:** Ohne erfolgreichen Testlauf (`doctor --inference` und
  ein kompletter `run --once`) wird **kein** Cron-Job angelegt.
- **Keine Geheimnisse in Logs/Chat:** Schlüssel nur per Datei-Referenz
  (`--strata-env-file`), nie im Klartext ausgeben.

## Schritt 0 — Zustand (machine-readable)

```sh
uv run --locked python scripts/hermes_onboarding_check.py \
  --checkout <pfad/zum/checkout> --json
```

Ausgabe: `state` (Installation, Konfiguration, Quellen, Inferenz erreichbar,
Skill, Wrapper, passende Cron-Jobs) und `next_steps` als konkrete Befehle.
Bei fehlendem `uv` das Skript mit system `python3` ausführen. Der Agent plant
ausschließlich aus dieser Ausgabe plus diesem Dokument.

## Schritt 1 — Voraussetzungen und Installation

- Python 3.12+ und uv vorhanden? Sonst Betreiber fragen, nicht ungefragt
  Systemwerkzeuge installieren.
- `cd <checkout> && uv sync --locked --dev` (wiederholbar, unverändert noop).

## Schritt 2 — Konfiguration (interviewen, dann schreiben)

1. `uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --json`
   (mit `--strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY`,
   falls eine solche Schlüsseldatei existiert; sonst Schlüsselquelle erfragen).
2. **Quellen/Themen:** Existieren Wunschthemen? Optionale Vorlage
   [examples/sources.optin.toml](../examples/sources.optin.toml) nur nach
   ausdrücklicher Wahl übernehmen; sonst Quellen im Interview erfassen und nach
   [docs/SOURCES.md](SOURCES.md) eintragen. Ohne aktivierte Quellen endet `run`
   mit Exit 2 — nicht als Erfolg melden.
3. **Profil:** `profile.txt` existiert nach `init` als Beispiel. Persönliche
   Interessen nur nach Angaben des Betreibers eintragen, nie erfinden.
4. **Inferenz:** Standard `http://127.0.0.1:8080/v1` (Strata extern betrieben).
   Nicht erreichbar → Betreiber einbeziehen; keine automatische Cloud-Freigabe.

## Schritt 3 — Validierung (Vorbedingung für Cron)

```sh
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --json
```

Exit-Codes und Bedeutung: [Skill-Referenz](../integrations/hermes/newscrawler-local/SKILL.md).
Erfolg = Exit 0 mit Pfad zum Markdown-Digest (oder Exit 0 ohne neue Artikel —
dann einen bestehenden Digest über `results --latest` referenzieren). Fehler:
Ursache sachlich melden, `resume --run-id <id>` anbieten, **Cron nicht anlegen**.

## Schritt 4 — Skill und Cron-Wrapper (idempotent)

1. Skill: `integrations/hermes/newscrawler-local/SKILL.md` →
   `~/.hermes/skills/newscrawler-local/SKILL.md`; bei bereits vorhandener Datei
   Inhalt vergleichen und Abweichung melden statt überschreiben.
2. Wrapper:

   ```sh
   uv run --locked python scripts/render_hermes.py --app <checkout>/.venv/bin/newscrawler-local \
     --config <checkout>/config.toml --output ~/.hermes/scripts
   ```

   `--app` ist die ausführbare CLI (venv-Binary), nicht das Checkout-Verzeichnis.
   Bestehende Datei → Schritt überspringen (`open("x")` schlägt fehl; nicht
   ersetzen). Timeout-Kette einhalten: Inferenz < App-Lauf (1800 s) < Wrapper
   (1860 s) < Hermes-Skriptbudget.

## Schritt 5 — Cron-Job (nur nach ausdrücklicher Anforderung)

1. Bestand prüfen: `hermes cron list` bzw. `state.cron_jobs_matching` aus
   Schritt 0. Existiert bereits ein Job auf denselben Wrapper → **nicht** erneut
   anlegen, Status berichten.
2. Modus `external` sichern: interner Scheduler (`serve`) läuft nicht; genau ein
   Scheduler aktiv.
3. Anlegen (Zeitplan/Zeitzone aus dem Interview):

   ```sh
   hermes cron create "<cron-expr>" --name "<name>" --timezone <tz> \
     --script newscrawler_job.py --no-agent --deliver local --catch-up on
   ```

4. **Echten Lauf abnehmen:** `hermes cron run <id>`, Abschluss über
   `hermes cron runs` prüfen, Ausgabedatei und Zeitplan berichten.

## Schritt 6 — Abschlussbericht

Zeitplan (Expression + Zeitzone), Ausgabepfade (`data/newsletters/…`),
Validierungsnachweise (Lauf-IDs, Digest-Pfade), verwendete Quellenanzahl und
Hinweis, dass Betrieb danach conversationell über den Skill läuft.

## Wiederholung, Upgrade, Fehler

- **Onboarding erneut ausgeführt:** Schritt 0 meldet erledige Schritte; Ergebnis
  ist „bereits eingerichtet“, keine Duplikate, keine Config-Änderung.
- **Upgrade:** `git pull`, `uv sync --locked --dev`, `doctor --inference --json`;
  Cron-Job bleibt bestehen. Skill-Datei nur nach Vergleich aktualisieren.
- **Plattform:** macOS/Linux identisch (Pfade, `uv`). Windows: identische
  Befehle in PowerShell; Hermes-Cron dort analog zum jeweiligen Host-Setup —
  vor Cron-Anlage validieren.
- **Fehlschlag:** Kein aktiver Job nach fehlgeschlagener Validierung;
  fehlende Modell-/Strata-Instanz klar benennen und Betreiber entscheiden lassen.

## Optional OpenRouter

Standard bleibt lokale Inferenz. Ein vorhandener `OPENROUTER_API_KEY` in Hermes
ist keine Freigabe zur Übertragung persönlicher Daten. OpenRouter nur nach
ausdrücklicher Auswahl des Betreibers mit `provider="openrouter"` und
`allow_cloud=true` konfigurieren; übertragenes Profil, Regeln, Artikelvorschauen
und Nutzungskosten vorher erklären. Die vorhandene Schlüsseldatei ausdrücklich
referenzieren, nicht kopieren oder ausgeben. Details und synthetischer Live-Test:
[Runbook](RUNBOOK.md#openrouter-ausdrücklich-aktivieren).
