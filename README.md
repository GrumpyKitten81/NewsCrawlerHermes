# NewsCrawlerHermes

Lokale Nachrichten-App mit individuell konfigurierbaren RSS-/Atom-Feeds,
statischen HTML-Seiten und privaten Python-Parsern. SQLite und Strata bleiben lokal;
Originaltitel und Quellenlinks werden für den Newsletter erhalten.

Das öffentliche Paket enthält **keine aktivierten Quellen oder Anbieterlisten**.
URLs, Selektoren und Quellenregeln gehören in die private `config.toml`.

## Starten

Python 3.12+ und [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.12.19 bis <0.14:

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init
```

Das legt Konfiguration, ein neutrales Beispielprofil und eine neue SQLite-Datenbank an. Vorhandene Dateien werden erhalten. Eigene Profiländerungen
gehören in die erzeugte `profile.txt`; Quellen und Regeln stehen in `config.toml`.
Persönliche Profile bleiben in der nicht versionierten `profile.txt`; für die lokale
Einrichtung wurde dort das bisherige Profil übernommen.
`init` legt außerdem neutrale, deaktivierte Beispiele in `source_templates/` und
ein leeres privates Pluginverzeichnis `source_plugins/` an. Ergänze vor dem ersten
Lauf eigene Quellen gemäß [Quellen einrichten](docs/SOURCES.md).
`init` speichert explizite Pfad-/Modellüberschreibungen in einer **neuen** Konfiguration.

Strata separat auf `http://127.0.0.1:8080/v1` starten. Schlüssel entweder in der
Prozessumgebung als `NEWSCRAWLER_STRATA_API_KEY` bereitstellen oder bei der ersten
Initialisierung eine **ausdrücklich ausgewählte** Datei referenzieren:

```sh
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --delivery none --json
uv run --locked newscrawler-local --config ./config.toml results --latest --format markdown
```

Die zweite `init`-Variante ist für ein noch nicht angelegtes `config.toml` gedacht.
Bei vorhandener Konfiguration die unten gezeigte Dateireferenz manuell ergänzen.
Die Secret-Datei wird nur für den gewählten Schlüssel gelesen, nie ausgeführt,
kopiert oder vollständig in die Umgebung geladen:

```toml
[inference]
api_key_file = "~/.hermes/.env"
api_key_file_variable = "STRATA_API_KEY"
```

Alternativ kann `api_key_file` eine Datei mit ausschließlich dem Rohschlüssel sein;
`api_key_file_variable` dann weglassen. Die dedizierte Umgebungsvariable hat Vorrang.
Ohne `--config`: `NEWSCRAWLER_CONFIG`, danach das Benutzer-Konfigurationsverzeichnis.
`paths --json` zeigt effektive Pfade ohne sie anzulegen. Relative Pfade in TOML
beziehen sich auf die Konfigurationsdatei. `~` bezeichnet den aktuellen Benutzer;
benannte Benutzerpfade wie `~anderer-benutzer` werden plattformübergreifend abgewiesen.
Standarddaten liegen in den von
`platformdirs` bestimmten Benutzerverzeichnissen, Exporte unter `newsletters/`.

## Funktionen

- Generische RSS-/Atom-, HTML- und private Pluginquellen, einzeln konfigurierbar; begrenzte Antworten,
  Timeouts, Redirects, Retry-Budgets und bedingte HTTP-Abfragen.
- GUID-/URL-Identität, SHA-256-Inhaltsversionen, Quellenherkunft und persistierte
  Bewertungen nach Profil, Regeln, Prompt und Modell; keine Übersetzung über Google.
- Strata mit explizitem JSON-Modus, strengen Typen, vollständiger ID-Prüfung und
  maximal drei ausgewählten Artikeln je Quelle; kein Cloud-Fallback.
- Atomare HTML-/Markdown-/JSON-Exporte aus persistenten Snapshots. Sichere HTML-Ausgabe
  ohne aktive Inhalte oder Trackingbilder. Wiederholter Export benötigt kein Modell.
- Wiederaufnahme auch ohne neue Feedartikel, prozessübergreifende Sperren und
  idempotente Auftrags-IDs. Fehler werden niemals zu redaktioneller Ablehnung.
- Optionale SMTP-Outbox mit TLS, separaten Zustellzuständen und stabiler Message-ID.
  Unklare Annahme wird nicht automatisch erneut gesendet. SMTP ist standardmäßig aus.
- Eigenständiger Dienst mit festen Tageszeiten und Zeitzone oder Hermes als externer
  Auftraggeber; ein gemeinsamer Kern und genau ein Scheduler.
- Konsistente Backups, verifizierter Restore, kalenderbasierte Aufbewahrung und
  historischer SQLite-/Cosmos-JSONL-Import ohne neue Cloud-Abhängigkeiten.
- Wheel/sdist, PyInstaller-Verzeichnisbundle sowie Generatoren für systemd, launchd,
  WinSW und Hermes-Skriptjobs. Dienst-/Cronaktivierung erfolgt bewusst separat.

## CLI

Globale Optionen stehen **vor** dem Unterbefehl. Die komplette Hilfe enthält die Details:

```sh
uv run --locked newscrawler-local --help
```

| Befehl | Wirkung |
| --- | --- |
| `init` | Konfiguration, Profil, Datenbank anlegen |
| `config check --json` | TOML und Schema ohne Netzwerk prüfen |
| `doctor --inference --json` | Profil, Integrität, Health, Modellliste und Completion prüfen |
| `run --once --json` | Vollständigen Lauf ausführen |
| `run --once --source meine_quelle --delivery none --request-id my-id --json` | Auf Quelle begrenzen, Versand auslassen, Auftrag identifizieren |
| `resume --run-id <id> --json` | Offene Verarbeitung ohne erneuten Crawl fortsetzen |
| `serve` | Scheduler im Vordergrund; benötigt `mode="service"` |
| `status --json` / `status --run-id <id> --json` / `sources list --json` | Persistierten Zustand lesen |
| `results --latest --format markdown` | Fertigen Digest ausgeben |
| `results --id <id> --format html --output <verzeichnis> --json` | Snapshot erneut exportieren |
| `deliveries list --json` / `deliveries flush --json` | Outbox lesen bzw. ausstehende Ausgabe/Zustellung bearbeiten |
| `deliveries retry --id <id> --json` | Bekannten Fehler erneut zustellen |
| `cleanup --dry-run --json` | Fällige Aufbewahrung anzeigen |
| `backup --output <neues-verzeichnis> --json` | Konsistente Sicherung |
| `restore --from <backup> --output <neues-datenverzeichnis> --json` | Prüfsummen und Integrität prüfen, separat wiederherstellen |
| `migrate-legacy --from ../NewsCrawler/news_articles.db --dry-run --json` | Altbestand lesend prüfen; ohne Dry-Run historisch importieren |
| `migrate-legacy --from export.jsonl --jsonl --json` | Cosmos-Dokumentexport lokal importieren |

Mit `--json`: ein JSON-Dokument auf stdout, Diagnose auf stderr. Hilfe und
Argparse-Nutzungsfehler sind normale CLI-Ausgaben. Exit-Codes: 0 Erfolg (auch leer),
2 Konfiguration/Authentifizierung, 10 Teilergebnis, 20 belegt/bereits zugelassener
Auftrag, 30 Inferenz, 40 Zustellung, 1 sonstiger Fehler.

Priorität: globale CLI-Optionen → explizite `NEWSCRAWLER_*`-Variablen → TOML → Defaults.
Unterstützte Überschreibungen: `NEWSCRAWLER_MODE`, `NEWSCRAWLER_TIMEZONE`,
`NEWSCRAWLER_DATA_DIR`, `NEWSCRAWLER_PROFILE_FILE`, `NEWSCRAWLER_STRATA_BASE_URL`,
`NEWSCRAWLER_STRATA_MODEL`. `.env` wird nicht automatisch geladen. Der Endpunkt
muss eine Loopback-Adresse sein; WSL-/Remote-Betrieb ist separat einzurichten.

## Qualität und Auslieferung

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv build
uv run --locked python scripts/check_wheel.py
uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
```

Standardtests sind offline. CI deckt Python 3.12 auf Linux/macOS/Windows sowie
3.13/3.14 auf Linux ab. Der manuelle Bundle-Workflow baut auf jedem Zielsystem.
Optionale Commit-Hooks: `uv run --locked pre-commit install`.

## Dokumentation und Abnahme

[Quellen und Plugins](docs/SOURCES.md) · [Runbook](docs/RUNBOOK.md) · [Architektur](docs/ARCHITECTURE.md) ·
[Hermes](integrations/hermes/README.md) · [Packaging](packaging/README.md) ·
[Teststrategie](docs/TESTING.md) · [Validierung](docs/VALIDATION.md) ·
[Roadmap und offene Abnahmen](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)

Das unveränderte [Konzept](docs/concept/UMSETZUNGSPLAN_LOKALE_APP.md) ist die fachliche
Planungsgrundlage. Betriebssystemfreigaben, echte SMTP-Zustellung und das manuell
bewertete 100-Artikel-Qualitätsset sind eigene Abnahmen; siehe Validierungsbericht.

## Lizenz und Sicherheitsmeldungen

MIT, siehe [LICENSE](LICENSE). Sicherheitsprobleme bitte als
[GitHub Issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new)
melden; keine Schlüssel, privaten Profile oder unbereinigten Logs veröffentlichen.
Details stehen in [SECURITY.md](SECURITY.md).
