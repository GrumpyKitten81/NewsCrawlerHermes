# Umsetzung und verbleibende Abnahme

Der Anwendungscode für P0–P7 ist implementiert. Die Freigabe auf realen Zielsystemen
ist von vorhandener Hardware, Diensten und einem manuell bewerteten Datensatz abhängig.

| Phase | Implementiert | Noch separat abzunehmen |
| --- | --- | --- |
| P0 Inferenznachweis | Explizite Schlüsselquellen, doctor, Modelle und JSON-Completion | 100 reale manuell bewertete Artikel, Qualität und p95-Benchmark |
| P1 Persistenz | Konfiguration, CLI, Artikelversionen, SQLite-Schema, OS-Locks, Status | Langzeitbetrieb auf jeder Zielplattform |
| P2 Quellen | Generische RSS-/Atom-/HTML-Parser, private Plugins und neutrale Vorlagen | Individuelle Quellenkonfiguration und Strukturänderungen |
| P3 Bewertung | Gemeinsamer Strata-Adapter, Batching, ID-/Typverträge, Wiederaufnahme | Fachliche Präzision/Recall gegen Referenzset |
| P4 Ausgabe | Persistente Snapshots, HTML/Markdown/JSON, SMTP-Outbox und Retry | Echte SMTP-Zustellung mit freigegebenem Testempfänger |
| P5 Service | Persistente Slots, DST, Catch-up, Stop/Timeout und Heartbeat | Reboot, Sleep/Wake und Strata-Verfügbarkeit vor Login pro OS |
| P6 Hermes | Skill, eigenständiger Wrapper und Skriptgenerator | Realer Cronlauf in bewusst aktivierter Betreiberkonfiguration |
| P7 Auslieferung | Wheel, Bundles, Servicegenerator, historische Importe, Backup/Restore | Windows/Linux-Bundle und Dienstinstallation, Signierung nach Bedarf |

Aktuelle Nachweise stehen in [VALIDATION.md](VALIDATION.md). Das ursprüngliche
[Konzept](concept/UMSETZUNGSPLAN_LOKALE_APP.md) bleibt unverändert. Eine Weboberfläche,
mehrere Nutzer und Volltext-Crawling gehören weiterhin zu optionalen Erweiterungen.

OpenRouter ist als explizites Cloud-Opt-in über denselben Kern implementiert (Issue #6).
Ein synthetischer Live-Lauf ist im Validierungsbericht dokumentiert. Weitere
Cloud-Anbieter sowie Claude-/Codex-CLI als Backend sind separate Erweiterungen.
