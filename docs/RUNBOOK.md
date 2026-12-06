# Runbook

Betriebsverantwortung: Projektbetreiber; Vertretung und Eskalationskontakt bei
produktiver Einrichtung festlegen. Strata wird separat betrieben und von dieser
App weder gestartet noch beendet. Alle Datenverzeichnisse müssen auf lokalem
Datenträger liegen, außerhalb synchronisierter Cloud-/Netzlaufwerke.

## Voraussetzungen und Installation

Benötigt werden Python 3.12+ und
[uv](https://docs.astral.sh/uv/getting-started/installation/) 0.12.19 bis <0.14.
Für Bewertung und Kuratierung ein lokales OpenAI-kompatibles Inferenz-Backend
mit geladenem Modell bereitstellen (Strata als Standard, alternativ Ollama oder
LM Studio; siehe „Modell-Backends“). Der Standardendpunkt ist
`http://127.0.0.1:8080/v1`.

Im Checkout die gelockten Abhängigkeiten installieren und initialisieren:

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init
```

`init` legt Konfiguration, Beispielprofil und SQLite-Datenbank sowie deaktivierte
Quellenvorlagen unter `source_templates/` und den privaten Ordner `source_plugins/`
an. Bestehende Dateien werden erhalten. Persönliche Interessen ausschließlich in
der nicht versionierten `profile.txt` pflegen und die Quellen wie unten beschrieben
einrichten. Das unveränderte Beispielprofil ist vor dem ersten Lauf anzupassen.

Explizite Pfad- und Modelloptionen von `init` werden nur in einer **neuen**
Konfiguration gespeichert. Nachträgliche Änderungen an Profil, Quellen oder
Datenpfaden in `config.toml` vornehmen.

## Schlüssel und Konfiguration

Den Strata-Schlüssel als `NEWSCRAWLER_STRATA_API_KEY` in der Prozessumgebung
bereitstellen oder eine ausdrücklich ausgewählte Datei referenzieren.
Bei einer neuen Installation kann die Initialisierung beispielsweise so erfolgen:

```sh
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY
```

Bei vorhandener Konfiguration die Referenz manuell im bestehenden
`[inference]`-Abschnitt ergänzen:

```toml
[inference]
api_key_file = "~/.hermes/.env"
api_key_file_variable = "STRATA_API_KEY"
```

Die Datei wird nur für den gewählten Schlüssel gelesen, nie ausgeführt, kopiert
oder vollständig in die Umgebung geladen. Für eine Datei mit ausschließlich dem
Rohschlüssel `api_key_file_variable` weglassen. Die dedizierte Umgebungsvariable
hat Vorrang. `.env` wird nicht automatisch geladen.

Dateirechte auf Secret-Quelle, Konfiguration, Daten und Backups auf den jeweiligen
Benutzer/Dienst begrenzen. Neue Nutzverzeichnisse erhalten 0700 und private Dateien
restriktive Rechte, soweit das Betriebssystem diese Modi unterstützt.

Priorität: globale CLI-Optionen → explizite `NEWSCRAWLER_*`-Variablen → TOML → Defaults.
Unterstützte Überschreibungen: `NEWSCRAWLER_MODE`, `NEWSCRAWLER_TIMEZONE`,
`NEWSCRAWLER_DATA_DIR`, `NEWSCRAWLER_PROFILE_FILE`, `NEWSCRAWLER_STRATA_BASE_URL`,
`NEWSCRAWLER_STRATA_MODEL`. Der Endpunkt
muss eine Loopback-Adresse sein; WSL-/Remote-Betrieb ist separat einzurichten.

Ohne `--config` gilt `NEWSCRAWLER_CONFIG`, danach das Benutzer-Konfigurationsverzeichnis.
`paths --json` zeigt effektive Pfade, ohne sie anzulegen. Relative Pfade in TOML
beziehen sich auf die Konfigurationsdatei. `~` bezeichnet den aktuellen Benutzer;
benannte Benutzerpfade wie `~anderer-benutzer` werden plattformübergreifend abgewiesen.
Standarddaten liegen in den von `platformdirs` bestimmten Benutzerverzeichnissen,
Exporte unter `newsletters/`.

## Modell-Backends (Strata, Ollama, LM Studio)

Alle Backends sprechen die OpenAI-Chat-Completions-API auf einer
Loopback-Adresse unter `/v1` (Port erforderlich). Es gibt keinen automatischen
Fallback: immer genau der konfigurierte Endpunkt wird verwendet.

| Backend | `base_url` | API-Key | `output_mode` |
| --- | --- | --- | --- |
| Strata (Standard) | `http://127.0.0.1:8080/v1` | erforderlich | `validated_json` |
| Ollama | `http://localhost:11434/v1` | keiner (`require_api_key = false`) | `validated_json` |
| LM Studio | `http://localhost:1234/v1` | keiner (`require_api_key = false`) | `json_schema` |

Beispiel für einen Backend ohne Authentifizierung:

```toml
[inference]
base_url = "http://localhost:11434/v1"
model = "qwen3:8b"
require_api_key = false
```

- `require_api_key = false` verzichtet auf den `Authorization`-Header, wenn
  kein Schlüssel gefunden wird; die Fehlermeldung bei fehlendem Schlüssel nennt
  diese Option.
- Lehnt das Backend `response_format` oder `reasoning_effort` ab (HTTP 400/422),
  nennt die Fehlermeldung den betroffenen Parameter und den passenden
  Konfigurationsschlüssel. Dafür werden höchstens 4096 Antwortbytes untersucht;
  rohe Backend-Fehlertexte werden nicht ausgegeben, da sie private Eingaben
  oder Zugangsdaten enthalten können.
- Chat-Templates mit Thinking-Ausgabe (z. B. LM Studio) legen die completions
  manchmal ausschließlich in `reasoning_content`. Akzeptiert wird dieses Feld
  nur, wenn es vollständig gegen das Antwortschema validiert — niemals
 teilweise Prosa.
- Kleine Modelle (z. B. 3B) kopieren Artikel-IDs in großen Batches oft nicht
  zuverlässig; dann `max_batch_articles` verkleinern (z. B. 5). Fehlgeschlagene
  Batches bleiben offen und werden vom nächsten Lauf automatisch neu bewertet.
- Nach jeder Umkonfiguration `doctor --inference --json` ausführen; es prüft
  Erreichbarkeit (`/health`, sonst `/v1/models`), Modellpräsenz und eine
  strukturierte Test-Completion gegen das aktive Backend.

Reale Smoke-Tests pro Backend (Modell geladen, dann):

```sh
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --json
```

Der dokumentierte Stand der Live-Validierung steht in
[VALIDATION.md](VALIDATION.md).

## Quellen vor dem ersten Lauf konfigurieren

Neue Konfigurationen enthalten `sources = []`. Entferne diese Zeile beim Einfügen
des ersten `[[sources]]`-Blocks aus `source_templates/` in die private `config.toml`.
URL und gegebenenfalls Selektoren anpassen, danach `enabled=true` setzen.
Ohne aktivierte Quellen beenden sich `run` und `serve` mit Exit 2; `doctor` meldet
hierfür eine Warnung. Vorhandene explizite Quellenlisten bleiben unverändert gültig.

Private Parser liegen standardmäßig in `source_plugins/` neben der Konfiguration.
Das Plugin wird nur bei einem ausgewählten, aktivierten Quelleneintrag ausgeführt.
Es hat die Rechte des App-Prozesses. Keine fremden Parser ungeprüft installieren.
Statisches HTML wird ohne Browser verarbeitet; JavaScript-Rendering, Pagination
und automatischer Volltextabruf sind nicht implementiert.

Vollständige Beispiele und Fehlerbehandlung: [Quellen und Plugins](SOURCES.md).

## Ersten Lauf prüfen

Nach Anpassung von Profil und Quellen sowie Einrichtung der Schlüsselreferenz:

```sh
uv run --locked newscrawler-local --config ./config.toml config check --json
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --delivery none --json
uv run --locked newscrawler-local --config ./config.toml results --latest --format markdown
```

`config check` validiert lokal ohne Netzwerk. `doctor` prüft Profil,
SQLite-Integrität und Strata-Health; mit `--inference` zusätzlich die authentifizierte
Modellliste und eine kleine Completion. Das bestätigt die konfigurierte
Antwortvalidierung, keine fachliche Modellqualität oder serverseitig erzwungene
JSON-Grammatik. Dafür das Referenzset gesondert bewerten.

## CLI-Referenz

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

## Regulärer Betrieb

Manuell `run --once --json`; Status über `status --json`, `sources list --json` und
`deliveries list --json`. Ergebnisse mit `results --latest --format markdown` lesen.
HTML-/Markdown-/JSON-Dateien liegen unter dem effektiven Exportpfad.

Eigenständig: `mode="service"` setzen und `serve` im Vordergrund starten oder die
[OS-Dienstdateien](../packaging/README.md) erzeugen und installieren.
Default: 09:00, 12:00 und 18:00 in Europe/Madrid. SIGINT/SIGTERM stoppt neue Arbeit;
ein aktiver Worker erhält die konfigurierte Stop-Frist, danach wird nur dieser
Worker beendet. Der nächste Lauf übernimmt abgebrochene Zustände unter dem Lock.

Hermes: Service stoppen, `mode="external"` setzen und die
[Hermes-Anleitung](../integrations/hermes/README.md) verwenden. Beim Rückwechsel
Hermes-Job pausieren, laufende Arbeit abschließen, dann Service aktivieren.
Ein alter Heartbeat allein berechtigt nie zur Übernahme eines belegten Locks.

## Fehlerbehandlung

| Befund | Maßnahme |
| --- | --- |
| Exit 2 | Konfigurationsfelder, Profil, Schlüsselquelle, Modellkennung und Authentifizierung prüfen |
| Exit 10 | Quellen-/Exportfehler im Ergebnis und Quellenstatus prüfen; Teilergebnisse bleiben erhalten |
| Exit 20 | Vorhandene Verarbeitung/identischen Auftrag abwarten; nicht in paralleler Schleife neu starten |
| Exit 30 | Strata, Gesamtbudget, JSON-Vertrag oder ID-Fehler prüfen; danach `resume --run-id <id> --json` |
| Exit 40 | Newsletter bleibt verfügbar; Outboxstatus prüfen, gezielt erneut zustellen |
| `interrupted` | `resume` verarbeitet offene Daten ohne erneuten Crawl; ein neuer `run` ruft Quellen zusätzlich ab |
| Export fehlt/beschädigt | `results --id <id> --format html --output <ziel> --json`; ursprünglicher Snapshot bleibt maßgeblich |
| Quelle HTTP 403 | Anbieterzugang prüfen; andere Quellen laufen weiter, kein Umgehen von Zugangssperren |
| Schema unbekannt | Passende App-Version/Backup verwenden; nie alte Binärdatei gegen neues Schema erzwingen |

stdout enthält bei `--json` genau ein Dokument, Diagnose geht auf stderr. Dienstlogs
werden über systemd/journal, launchd-Logpfade beziehungsweise WinSW gesammelt.
Service-Laufstatus steht zusätzlich in SQLite. Keine vollständigen Prompts oder
Zugangsdaten in Supportberichte übernehmen. Logrotation beim Diensthost einrichten.

## SMTP einrichten und Zustellung klären

SMTP ist aus. Zum Aktivieren vollständige Einstellungen ergänzen:

```toml
[smtp]
enabled = true
host = "smtp.example.com"
port = 587
tls = "starttls"
username = "reader@example.com"
password_env = "NEWSCRAWLER_SMTP_PASSWORD"
sender = "reader@example.com"
recipients = ["reader@example.com"]
```

Alternativ `tls="tls"` mit dem passenden Port. Zertifikatsprüfung bleibt aktiv.
Das Passwort wird erst bei aktivierter Zustellung benötigt. `--delivery none`
unterdrückt Versand und die Anlage neuer SMTP-Aufträge für diesen Lauf.

`deliveries flush --json` verarbeitet exportierbare Newsletter und `pending`-Aufträge,
ohne Crawl oder Modell. `deliveries retry --id <id> --json` wiederholt bekannte Fehler.
Bei `unknown` erst beim Mailserver/Empfänger anhand Message-ID klären. Nur nach
bewusster Abwägung `--accept-duplicate-risk` ergänzen. SMTP bietet keine garantierte
exakt einmalige Zustellung; stabile Message-IDs ersetzen diese Prüfung nicht.

## Backup, Restore und Upgrade

```sh
uv run --locked newscrawler-local --config ./config.toml backup --output /absoluter/neuer/backup-pfad --json
uv run --locked newscrawler-local restore --from /absoluter/backup-pfad --output /absoluter/neuer/datenpfad --json
```

Das Backup verwendet die SQLite-Backup-API und enthält Profil, Originalkonfiguration,
verfügbare Exporte und SHA-256-Manifest. Secret-Dateien werden nicht mitkopiert.
Sicherungsziel getrennt vom Exportpfad wählen. Intervall, externes Sicherungsmedium
und Aufbewahrung müssen beim Betreiber eingerichtet werden.

Restore prüft alle Manifestdateien und SQLite-Integrität. Nur ein **neues** Ziel ist
erlaubt. Danach `config.original.toml` separat kopieren und `[storage].data_dir`,
`[profile].file`, `[output].directory` sowie Secret-Referenz auf das Restore-Ziel
anpassen. Newsletter werden beim nächsten Lauf/Outbox-Flush aus Snapshots erneut
exportiert, damit alte absolute Pfade nicht weiterverwendet werden. Historische
`sent`-Zustellungen werden nicht erneut gesendet; unterbrochene `sending` werden `unknown`.
Vor Produktivwechsel Mengen, Stichproben, `doctor` und einen Probeexport prüfen.

Upgrade: Scheduler stoppen, Ende aktiver Arbeit prüfen, Backup anlegen, neues Paket
installieren, `doctor` und Probeexport prüfen, Scheduler starten. Rollback nur mit
passendem Schema oder eigenständig geprüftem Restore. Keine ungetestete Down-Migration.

## Migration und Aufbewahrung

`migrate-legacy --from ../NewsCrawler/news_articles.db --dry-run --json` prüft den
Altbestand ausschließlich lesend. Ohne Dry-Run importieren; Wiederholungen werden
per Dateifingerprint erkannt. `--jsonl` akzeptiert exportierte Cosmos-Dokumente.
Legacy-Hashes, Titelübersetzungen, rohe Datumswerte und ursprüngliche Relevanz bleiben
als Herkunft erhalten. Unklare Zeitzonen werden gemeldet, nicht still als UTC behandelt.
Importierte Artikel sind historisch und für automatische Zustellung gesperrt.

Wartung läuft vor einem Verarbeitungslauf höchstens wöchentlich. Vorab mit
`cleanup --dry-run --json` prüfen. Kalenderbasierte Defaults: sechs Monate Inhalte,
zwölf Monate Identitätsmarker. Offene Bewertungen, nicht exportierte Newsletter und
nicht bestätigte Zustellungen sind geschützt. Exporte werden nur innerhalb des
konfigurierten Exportverzeichnisses entfernt. Backups unterliegen eigener Aufbewahrung.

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

Weitere Details: [Teststrategie](TESTING.md), [Paket- und Bundle-Builds](../packaging/README.md),
[Validierungsnachweise](VALIDATION.md) und [offene Abnahmen](ROADMAP.md).

## OpenRouter ausdrücklich aktivieren

Lokale Inferenz bleibt der Standard. OpenRouter ist der einzige unterstützte
Cloud-Endpunkt; weder ein lokaler Fehler noch ein vorhandener Hermes-Schlüssel
aktiviert Cloud-Nutzung. Im bestehenden `[inference]`-Abschnitt beispielsweise:

```toml
[inference]
provider = "openrouter"
allow_cloud = true
base_url = "https://openrouter.ai/api/v1"
model = "google/gemini-3.1-flash-lite"
output_mode = "json_schema"
require_api_key = true
api_key_env = "NEWSCRAWLER_OPENROUTER_API_KEY"
api_key_file = "~/.hermes/.env"
api_key_file_variable = "OPENROUTER_API_KEY"
max_batch_articles = 5
max_output_tokens = 2048
max_retries = 2
```

Das ist eine ausdrückliche Freigabe zur Übertragung des geladenen Interessenprofils,
der jeweiligen Quellenregeln sowie Artikelvorschauen an OpenRouter und den dort
gewählten Modellanbieter: temporäre Artikel-IDs, Quellen-IDs, Sprache, Titel bis
300 Zeichen, Teaser bis 500 Zeichen zur Bewertung beziehungsweise bis 200 Zeichen
zur Kuratierung. Die App sendet keine Datenbankdatei oder Profil-Datei als Anhang;
der Profiltext ist Bestandteil der Anfrage. API-Schlüssel gehen nur als
Authentifizierungsheader an OpenRouter. Die dedizierte Umgebungsvariable hat
Vorrang vor der ausdrücklich benannten Schlüsseldatei. Keine automatische Suche
in Hermes-Profilen und kein Übernehmen des lokalen Strata-Schlüssels.

Die API verwendet ein ausdrücklich gewähltes Modell, keinen Auto-Router und keine
Modellliste für Fallbacks. `require_parameters=true` verhindert das stille Ignorieren
angefragter Parameter; `allow_fallbacks=false` deaktiviert OpenRouters Anbieterfallbacks.
`data_collection="deny"` schränkt die Anbieterauswahl gemäß OpenRouter-Datenrichtlinien
ein, ist aber keine Zusicherung lokaler Verarbeitung oder vollständiger Nicht-Speicherung.
Siehe [OpenRouter Routing](https://openrouter.ai/docs/guides/routing/provider-selection)
und [Structured Outputs](https://openrouter.ai/docs/guides/features/structured-outputs).
Nicht unterstützte Formate/Parameter liefern Fehler statt stiller Anpassungen.
`reasoning_effort` wird bei OpenRouter in `reasoning.effort` abgebildet; die
Unterstützung hängt vom konkreten Modell ab. Bei Umstellung von Strata dessen
`reasoning_effort`-Eintrag gegebenenfalls entfernen.

`doctor --inference` prüft die Modellliste und führt eine kostenpflichtige kleine
Completion aus. `doctor` ohne `--inference` prüft bei OpenRouter nur die Erreichbarkeit
über `/models`, nicht Konto, Guthaben oder Modellqualität. HTTP 402 meldet
Guthaben-/Ausgabenlimits mit Exit 2; 401/403 Authentifizierungsprobleme, 404 ein
nicht verfügbares Modell bzw. einen Endpunkt. Bei 429/5xx gelten die konfigurierten
begrenzten Wiederholungen und die Gesamtdeadline. Auch fehlgeschlagene oder
wiederholte Anfragen können Kosten verursachen; die App ersetzt kein Kontobudget.
Preise, Kontext- und Ratenlimits sind modell-/anbieterabhängig und vor Nutzung im
[Modellkatalog](https://openrouter.ai/models) und unter
[Limits](https://openrouter.ai/docs/api/reference/limits) zu prüfen. Ausgabenlimits
im OpenRouter-Konto bzw. am Schlüssel setzen. Ein eingestelltes Modell wird nicht
automatisch ersetzt: explizit ein neues Modell konfigurieren und erneut prüfen.
Provider-, Endpoint-, Modell- und Revisionswechsel ändern den Bewertungsfingerprint;
bereits ausgegebene Artikel bleiben gegen erneute Ausgabe geschützt.

Ein kleiner echter End-to-End-Test mit ausschließlich erfundenen Daten, temporärer
Datenbank und neutralem Profil (kein SMTP, keine echten Nachrichtenquellen):

```sh
uv run --locked python scripts/smoke_openrouter.py --allow-cloud --model google/gemini-3.1-flash-lite --key-file ~/.hermes/.env
```

Dieser Test ist kostenpflichtig und gehört nicht zu den Standardtests. Er verlangt
`--allow-cloud`, verwendet JSON-Schema und maximal 256 Ausgabetokens pro Anfrage.
Die bestehende lokale Konfiguration wird nicht verändert. Zur Rückkehr zum lokalen
Modell `provider="local"`, `allow_cloud=false`, lokalen Endpunkt und dessen Modell
sowie Schlüsselreferenz setzen. Es findet kein automatischer Wechsel statt.

Claude- und Codex-CLI sind keine unterstützten Inferenzbackends dieser Version.
Eine spätere CLI-Anbindung benötigt einen eigenen Prozessadapter mit kontrollierten
Rechten, Zeitlimits und demselben JSON-/ID-Vertrag; sie startet nicht implizit durch
die Auswahl von OpenRouter.
