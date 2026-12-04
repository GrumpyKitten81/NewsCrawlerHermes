# Roadmap

Das Grundgerüst ist die Vorbereitung der Umsetzung, keine abgeschlossene P1.

| Phase | Stand | Nächstes Ergebnis |
| --- | --- | --- |
| Bootstrap | eingerichtet | Installierbares Paket, Konfigurationsprüfung, CI und Dokumentation |
| P0 Inferenznachweis | offen | Strata-Schlüsselquelle, authentifizierter JSON-Vertrag, Referenzartikel und Messung |
| P1 Paket/Persistenz | begonnen | Datenmodelle, SQLite-Schema/Migrationen, Locks, `init` und Laufstatus |
| P2 Quellen | offen | Neun Quellen mit Konfigurationen und gespeicherten Fixtures, Profilübernahme |
| P3 Bewertung/Kuratierung | offen | Validierter gemeinsamer Strata-Adapter und Wiederaufnahme |
| P4 Ausgabe/Zustellung | offen | Snapshots, sichere Exporte und optionale SMTP-Outbox |
| P5 Service | offen | Feste Tageszeiten, Catch-up, Heartbeat und Stop-Verhalten |
| P6 Hermes | offen | Skill, deterministischer Wrapper und real geprüfter Cronlauf |
| P7 Auslieferung/Migration | offen | OS-Bundles, Service-Dateien, Import, Backup/Restore und Rollback |

Noch aus dem ursprünglichen Projekt zu übernehmen: Quellenadressen/Parsingregeln,
Interessenprofil und bei Bedarf historischer Datenbestand. Sie liegen hier nicht
vor; der Boilerplate enthält dafür keine erfundenen produktiven Einstellungen.

P0 klärt die Inferenzstrategie vor P3. Nach P1 zunächst Heise und Málaga als
repräsentative Parserpfade umsetzen, dann weitere Quellen. Service und Hermes
verwenden den stabilen CLI-Kern nach dem ersten vollständigen lokalen Dateiexport.
Aufwand und Definition of Done: Abschnitte 15 und 19 des
[Konzepts](concept/UMSETZUNGSPLAN_LOKALE_APP.md).
