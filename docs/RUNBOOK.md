# Runbook

## Status und Zuständigkeit

Stand: Grundgerüst. Betriebsverantwortung: Projektbetreiber, konkrete Vertretung
noch festzulegen. Es gibt noch keinen produktiven Service, Datenbestand oder
Versand. Für Livebetrieb ist die Abnahme von P0–P7 erforderlich.

## Installation und lokale Prüfung

Im Repository mit Python 3.12+ und uv 0.12.19 bis <0.13:

```sh
uv sync --locked --dev
uv run --locked newscrawler-local --version
uv run --locked newscrawler-local paths --json
uv run --locked newscrawler-local --config config.example.toml config check --json
```

Standardpfade sind benutzerabhängig; die Ausgabe von `paths` ist maßgeblich.
Sie zeigt noch keine angelegten Verzeichnisse. Eine eigene Konfiguration explizit
mit `--config` übergeben. Relative Profilpfade werden gegen deren Verzeichnis
aufgelöst. Die aktuelle Prüfung bestätigt Schema, keine Erreichbarkeit oder
fachliche Eignung von Strata und kein vollständiges Interessenprofil.

## Start und Stop

Die vorhandenen CLI-Befehle beenden sich nach ihrer Ausgabe. Es ist kein Stop- oder
Cleanup-Schritt erforderlich. `run`, `init`, `serve`, `doctor`, `status` und
`backup` aus dem Konzept sind noch nicht implementiert. Service-Vorlagen und
Hermes-Zeitpläne erst nach Implementierung und Abnahme aktivieren.

## Ausgabe und Fehlerbehebung

| Symptom | Prüfung / Maßnahme |
| --- | --- |
| `uv sync --locked` meldet veralteten Lock | Projektänderung prüfen; in der Entwicklung bewusst `uv lock` ausführen und Lockänderung mitprüfen |
| Python 3.12 fehlt | Python 3.12 installieren oder durch uv bereitstellen lassen |
| CLI nicht gefunden | `uv sync --locked --dev`, dann über `uv run --locked` starten |
| Exit 2 beim Konfigurationscheck | Expliziten Dateipfad, TOML-Syntax und gemeldete Feldnamen prüfen |
| Endpoint wird abgewiesen | Loopback-Adresse, expliziten Port und `/v1` verwenden |
| SMTP lässt sich nicht aktivieren | Versand ist noch nicht implementiert; `enabled=false` beibehalten |

Mit `--json` liefern die vorhandenen Operationen genau ein JSON-Dokument.
Konfigurationsfehler liefern Exit 2, `status=failed` und eine Fehlerkategorie;
Diagnose steht auf stderr. Argparse-Nutzungsfehler, Hilfe und Version sind normale
CLI-Ausgaben, keine JSON-Antworten. Es gibt noch keine Logdateien.

## Zugangsdaten

Für die Bootstrap-Prüfung werden keine Secrets benötigt. Der zukünftige
Strata-Adapter verwendet ausschließlich die dedizierte Variable
`NEWSCRAWLER_STRATA_API_KEY`; `.env.example` dokumentiert sie, lädt sie aber nicht.
Dienstkonto und Hermes müssen später die gewählte Secret-Quelle explizit erhalten.

## Vor Livebetrieb auszufüllen und zu prüfen

| Ablauf | Offene Arbeit / Abnahmekriterium |
| --- | --- |
| Inferenznachweis | Authentifizierte Modelle, JSON-Modus, Timeouts und Modellqualität prüfen; Versionen und Hardware erfassen |
| Betrieb | Dienstkonto, absolute Konfigurations-/Datenpfade, genau einen Scheduler und Strata-Lebenszyklus festlegen |
| Start/Stop | Je OS konkrete Installation, Graceful Shutdown und Neustart prüfen |
| Monitoring | Heartbeat, offene Bewertungen, Quellenfehler, Outbox und Eskalationskontakt ergänzen |
| Backup | Konsistente SQLite-Backup-API samt Konfiguration/Exporten implementieren; Ziel, Intervall und Aufbewahrung festlegen |
| Restore | Service stoppen, Backup in separates lokales Verzeichnis wiederherstellen, Integrität und Stichprobe prüfen |
| Upgrade/Rollback | Backup vor Migration; kompatibles Schema nachweisen oder vollständigen Restore prüfen |
| SMTP-Vorfall | `unknown` nach unklarer Annahme separat klären; gezielter Retry ohne erneute Bewertung |
| Aufbewahrung | Offene Arbeit schützen; zunächst sechs Monate Inhalte, zwölf Monate Identitätsmarker; Dry-Run prüfen |

Diese Abläufe sind Zielvorgaben, keine heute ausführbaren Befehle. Konkrete
Kommandos und getestete Wiederanlaufzeiten werden mit den jeweiligen Phasen ergänzt.
