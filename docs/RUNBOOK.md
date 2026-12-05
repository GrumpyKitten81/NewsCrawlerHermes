# Runbook

Betriebsverantwortung: Projektbetreiber; Vertretung und Eskalationskontakt bei
produktiver Einrichtung festlegen. Strata wird separat betrieben und von dieser
App weder gestartet noch beendet. Alle Datenverzeichnisse müssen auf lokalem
Datenträger liegen, außerhalb synchronisierter Cloud-/Netzlaufwerke.

## Einrichtung und Prüfung

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --config ./config.toml --data-dir ./data init --strata-env-file ~/.hermes/.env --strata-key-name STRATA_API_KEY
uv run --locked newscrawler-local --config ./config.toml config check --json
uv run --locked newscrawler-local --config ./config.toml doctor --inference --json
uv run --locked newscrawler-local --config ./config.toml run --once --delivery none --json
```

`init` liefert ein neutrales Beispielprofil aus. Das persönliche Interessenprofil
ausschließlich in der nicht versionierten `profile.txt` pflegen.
`init` erhält vorhandene Dateien; nachträgliche Änderungen an Schlüsselreferenz,
Profil, Quellen oder Datenpfad bewusst in `config.toml` vornehmen. Dateirechte auf
Secret-Quelle, Konfiguration, Daten und Backups auf den jeweiligen Benutzer/Dienst
begrenzen. Die App legt neue Nutzverzeichnisse mit 0700 und private Dateien mit
restriktiven Rechten an, soweit das Betriebssystem diese Modi unterstützt.

`doctor` prüft Profil und SQLite-Integrität sowie Strata-Health. Mit `--inference`
kommen authentifizierte Modellliste und eine kleine Completion hinzu. Ein Erfolg
bestätigt die konfigurierte Antwortvalidierung, keine fachliche Modellqualität oder
serverseitig erzwungene JSON-Grammatik. Dafür das Referenzset gesondert bewerten.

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
