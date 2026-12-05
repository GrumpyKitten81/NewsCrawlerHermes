# Teststrategie

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv run --locked pytest --cov --cov-report=term-missing
uv build
uv run --locked python scripts/check_wheel.py
```

Standardtests sperren Netzwerk im Testprozess mit `pytest-socket`. Echte Quellen-
und Inferenztests sind separat zu aktivieren; `live` ist standardmäßig ausgeschlossen.
HTTP-Fakes verwenden `httpx.MockTransport`; Parser laufen gegen gespeicherte Bytes.

| Bereich | Geprüfte Eigenschaften |
| --- | --- |
| Pipeline | Vollständiger Lauf, zweiter identischer Lauf, ID-Deduplikation, 304 mit offenen Bewertungen, Profiländerung, Refiner- und Exportwiederaufnahme |
| Repository | Echte SQLite-Dateien, Inhaltsversionen, GUID-Identität, Schema-Ablehnung, Integrität und verwaiste Läufe |
| Prozessmodell | Zweiter echter Prozess am selben Lock; kontrolliertes Beenden eigener Worker bei Stop/Timeout |
| Parser | Anbieterneutrale RSS-/Atom-Fixtures, HTML-Layouts und CSS-Selektoren, RSS/Atom-Fallbacks, defekte Antworten, Trackingparameter und Zeitzonenunsicherheit |
| Inferenz | Strenge Typen, unbekannte Felder, fremde/fehlende IDs, Authfehler und begrenzte Korrekturversuche |
| Rendering | Titel-Escaping, Script-/Trackingentfernung, sichere Links, reproduzierbarer Snapshot |
| SMTP | Akzeptiert, explizit abgelehnt und verlorene DATA-Antwort als unterschiedliche persistierte Zustände |
| Wartung | Backup/Restore, manipuliertes Backup, historischer idempotenter Import, Schutz offener Arbeit und echte Kalendermonate |
| Scheduler/Hermes | DST-Lücke und doppelte Uhrzeit, latest-only Catch-up, stille leere Ausgabe, Exit-20-Normalisierung und Dienstpfade mit Leerzeichen |

CI führt die Offline-Prüfungen auf der definierten Python-/OS-Matrix aus. Ein
separater manueller Workflow baut und prüft PyInstaller-Bundles je Zielsystem.
Zusätzlich werden private Pluginfehler, nicht aktivierte Plugins, Parseränderungen
bei bedingten HTTP-Abfragen und unveränderte Artikelidentitäten geprüft. Frische
Initialisierung hat keine aktiven Quellen und überschreibt keine lokalen Dateien.

Das Wheel wird in einer leeren Umgebung mit gelockten Runtime-Abhängigkeiten
installiert und außerhalb des Checkout-Verzeichnisses geprüft. Wheel und Bundle
führen zusätzlich vollständige HTML- und externe Pluginläufe gegen einen temporären
Loopback-Testserver aus, ohne Internet, echten Modellaufruf oder Mailversand.

[Validierung](VALIDATION.md) trennt tatsächlich ausgeführte Live-Prüfungen von noch
notwendigen Plattform-, SMTP-, Cron- und Modellqualitätsabnahmen. Die Genauigkeitsziele
im Konzept sind ohne manuell gelabeltes Referenzset nicht als erreicht anzusehen.

## Manuell gelabeltes Qualitätsset

`scripts/evaluate_reference.py` benötigt mindestens 100 echte, durch Menschen
bewertete JSONL-Zeilen. Felder: `id`, `source_id`, `title`, `content`, `lang`,
`relevant` (Boolean). IDs müssen eindeutig und Quellen in der Konfiguration bekannt
sein. Automatische Altlabels sind keine unabhängige Ground Truth.

```sh
uv run --locked python scripts/evaluate_reference.py --config config.toml --dataset /absoluter/pfad/reference.jsonl --output /absoluter/pfad/benchmark.json --repeats 3
```

Das Werkzeug misst Relevanzpräzision/Recall, Laufzeiten, p50/p95 nach Nearest Rank
und erfasst Modellrevision, Plattform und Datensatzhash. Wenige Wiederholungen sind
nur erste Orientierungswerte; für belastbare Quantile mehr Wiederholungen wählen.
Story-Deduplikation, Kalt-/Warmlauf und parallele Hermes-Nutzung gesondert beurteilen.
