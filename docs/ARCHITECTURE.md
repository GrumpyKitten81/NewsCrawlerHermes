# Architektur

## Techstack

| Aufgabe | Entscheidung |
| --- | --- |
| Laufzeit, Paketierung | Python 3.12+, `src`-Layout, Hatchling, Wheel/sdist, uv mit Lockdatei |
| CLI und Konfiguration | `argparse`, `tomllib`, Pydantic 2, `platformdirs` |
| Persistenz (vorbereitet) | Standardbibliothek `sqlite3`, versionierte SQL-Migrationen |
| HTTP und Parser (vorbereitet) | `httpx`, `feedparser`, BeautifulSoup mit explizitem Standardparser `html.parser` |
| Ausgabe (vorbereitet) | Jinja2 mit Autoescaping, `nh3` zur HTML-Bereinigung |
| Betrieb (vorbereitet) | `portalocker`, `zoneinfo`, `tzdata`; feste tägliche Zeitfenster |
| Qualität | Ruff, mypy strict, pytest, pytest-socket, GitHub Actions |

Runtime-Abhängigkeiten für die Zielmodule sind bereits deklariert und gelockt.
SQLite und SMTP benötigen keine zusätzlichen Datenbank-/Cloud-SDKs. Strata und
Hermes bleiben externe, getrennt installierte Voraussetzungen.

## Heute implementiert

`cli.py` stellt Version, Hilfe, Standardpfade und lokale TOML-Schemaprüfung bereit.
`settings.py` prüft Version, Typen, unbekannte Felder, Zeitzone, Tageszeiten und
Loopback-Endpoint. `paths.py` berechnet plattformspezifische absolute Verzeichnisse,
ohne sie anzulegen. Import und Konstruktion führen keine Netzwerkaufrufe aus.
`__version__` stammt aus den installierten Paketmetadaten.

Die Konfiguration erlaubt `mode=service` bereits als Zielmodus. Das startet keinen
Scheduler. SMTP kann im Grundgerüst ausschließlich deaktiviert sein. Profildateien
werden als Pfad aufgelöst, aber noch nicht fachlich geprüft. Remote-Strata über
WSL/andere Hosts erfordert später eine ausdrücklich dokumentierte Erweiterung.

## Vorbereitete Modulgrenzen

| Bereich | Verantwortung bei Implementierung |
| --- | --- |
| `models.py` | Reine Datenmodelle, getrennte technische und fachliche Zustände |
| `pipeline.py` | Ein gemeinsamer Anwendungsfall für CLI, Service und Hermes |
| `repository.py`, `migrations/` | Transaktionen, Schema-Versionen, Integrität und Wiederaufnahme |
| `sources/` | Explizite Registry, begrenzter Transport, reine Parser |
| `inference/`, `evaluation.py`, `refinement.py` | Gemeinsamer Strata-Adapter, Verträge und Kuratierung |
| `delivery/`, `templates/` | Snapshot-Rendering, atomare Exporte, optionale SMTP-Outbox |
| `runtime/` | Prozesslocks, Scheduler, Heartbeat und kontrollierter Stop |

Diese Fachmodule enthalten bislang ausschließlich ihre Aufgabenbeschreibung.
Noch keine Datenbank, Hintergrundprozesse oder externen Nebenwirkungen.

## Verbindliche Regeln für die Folgephasen

- Genau ein Scheduler besitzt den Zeitplan; beide Betriebsarten nutzen denselben Kern.
- Technische Fehler bleiben wiederholbar und werden nicht als Ablehnung gespeichert.
- Daten vor Inferenz sichern; keine Datenbanktransaktion während Netzwerkaufrufen halten.
- Kein automatischer Cloud-Fallback, keine Geheimnisse in CLI-Argumenten oder Logs.
- JSON auf stdout, Diagnose auf stderr; Rückgabecodes gemäß Konzept erweitern.
- Nur unter einem erworbenen Betriebssystem-Lock schreiben; kurze SQLite-Transaktionen.
- Feedtexte und Modellantworten ausschließlich als untrusted Daten behandeln.

Das vollständige Schema, Zustandsmodell und die Betriebsverträge stehen in den
Abschnitten 6–13 des [Konzepts](concept/UMSETZUNGSPLAN_LOKALE_APP.md).
