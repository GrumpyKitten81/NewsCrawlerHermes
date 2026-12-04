# Projektdokumentation

| Dokument | Zweck und Status |
| --- | --- |
| [Konzept](concept/UMSETZUNGSPLAN_LOKALE_APP.md) | Unveränderte Planungsgrundlage aus dem Vorprojekt; beschreibt Zielverhalten und damalige Beobachtungen |
| [Architektur](ARCHITECTURE.md) | Aktueller Umfang, Techstack und Modulgrenzen |
| [Runbook](RUNBOOK.md) | Heute ausführbare Schritte; spätere Betriebsabläufe als offen markiert |
| [Teststrategie](TESTING.md) | Lokale Checks, CI und spätere Abnahmekriterien |
| [Roadmap](ROADMAP.md) | P0–P7, Abhängigkeiten und fehlende Eingaben |
| [ADR 0001](adr/0001-python-package-at-repository-root.md) | Paket direkt im Repository statt `local_app/` |

Die Implementierung und diese Statusdokumentation bestimmen, was heute verfügbar
ist. Zielbefehle aus dem Konzept sind erst mit ihrer Implementierung ausführbar.
Bei fachlichen Änderungen Konzeptbezug und passende ADR dokumentieren; historische
Beobachtungen im Ursprungskonzept nicht nachträglich als aktuelle Messung umdeuten.
