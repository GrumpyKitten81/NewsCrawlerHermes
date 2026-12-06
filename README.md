# NewsCrawlerHermes

Ein persönlicher Newsletter aus den Nachrichtenquellen, die dich interessieren.
NewsCrawlerHermes ist aus einem früheren NewsCrawler-Projekt auf Azure entstanden
und führt dessen Idee als lokale Anwendung weiter: Nachrichten sammeln, anhand
deines Interessenprofils auswählen und als Newsletter zusammenstellen.

## Eigene Quellen im Mittelpunkt

Kern des Projekts ist ein Plugin-System für Nachrichtenquellen. RSS-/Atom-Feeds und
statische Webseiten lassen sich konfigurieren; für besondere Formate ergänzt du einen eigenen
Python-Parser als Plugin. Abruf, Speicherung und Newsletter-Erstellung übernimmt
der gemeinsame Anwendungskern. So lassen sich weitere Quellen hinzufügen, ohne
die Anwendung für jeden Anbieter umzubauen.

Es sind keine Nachrichtenanbieter vorkonfiguriert. Du bestimmst Quellen,
Interessenprofil und Regeln; persönliche Einstellungen und Plugins bleiben lokal.

## Vom Artikel zum Newsletter

Die App sammelt Artikel aus deinen Quellen und bewertet sie mit einem lokalen
Sprachmodell über Strata. Daraus entsteht ein personalisierter Newsletter mit
Originaltiteln und Quellenlinks, verfügbar als HTML, Markdown oder JSON und
optional per E-Mail. Die Verarbeitung läuft manuell, als Dienst oder über Hermes.

## Einstieg und Dokumentation

Installation, Konfiguration und Betrieb stehen im [Runbook](docs/RUNBOOK.md).
Die Anleitung [Quellen und Plugins](docs/SOURCES.md) zeigt, wie du eigene Quellen
hinzufügst und Parser erweiterst. Einen Beispiel-Newsletter aus synthetischen
Artikeln und drei opt-in-Beispielfeeds zeigt [Beispiele und Beispiel-Newsletter](docs/SAMPLE.md).

- [Architektur](docs/ARCHITECTURE.md) und [ursprüngliches Konzept](docs/concept/UMSETZUNGSPLAN_LOKALE_APP.md)
- [Hermes-Integration](integrations/hermes/README.md) und [Auslieferung](packaging/README.md)
- [Tests](docs/TESTING.md), [Validierung](docs/VALIDATION.md) und [Roadmap](docs/ROADMAP.md)
- [Änderungen](CHANGELOG.md)

## Lizenz und Sicherheitsmeldungen

Das Projekt steht unter der [MIT-Lizenz](LICENSE). Sicherheitsprobleme bitte als
[GitHub Issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new)
melden; Hinweise zum Umgang mit privaten Daten stehen in [SECURITY.md](SECURITY.md).
