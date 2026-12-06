# NewsCrawlerHermes

*English: [README.md](README.md)*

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
OpenAI-kompatiblen Sprachmodell — standardmäßig Strata, alternativ Ollama und
LM Studio (`require_api_key = false`). Daraus entsteht ein personalisierter Newsletter mit
Originaltiteln und Quellenlinks, verfügbar als HTML, Markdown oder JSON und
optional per E-Mail. Die Verarbeitung läuft manuell, als Dienst oder über Hermes.
Es gibt keinen automatischen Cloud-Fallback: Inferenz läuft nur gegen den
konfigurierten Endpunkt, E-Mail-Versand bleibt deaktiviert, bis du ihn
ausdrücklich einschaltest.

## Schnellster Einstieg: Hermes übergeben

Repository klonen und Hermes Agent beauftragen — ohne manuelle CLI, ohne TOML,
ohne eigene Cron-Anmeldung:

```text
Richte NewsCrawlerHermes aus diesem Checkout ein: <Pfad/zum/Checkout>.
Installiere die App, frag mich nur, was du wissen musst (Quellen oder Themen,
Zeitplan, Zeitzone), validiere einen echten Lauf und lege danach einen
wiederkehrenden News-Digest-Job an. Zustellung lokal lassen, außer ich
stimme E-Mail ausdrücklich zu.
```

Hermes folgt dem verbindlichen Ablauf in [docs/ONBOARDING.md](docs/ONBOARDING.md),
prüft den Zustand maschinenlesbar, installiert App und Skill, konfiguriert mit dir
Inferenz und Quellen, validiert einen echten Durchlauf und plant erst dann den
Job. Schritt für Schritt mit Beispielbericht:
[docs/QUICKSTART.md](docs/QUICKSTART.md) (Englisch).

Beispielausgabe gefällig, bevor du irgendetwas konfigurierst? Ein synthetischer
Beispiel-Newsletter (derselbe Renderer wie in Produktion, offline und
reproduzierbar) liegt in [examples/sample_digest/](examples/sample_digest/);
opt-in-Beispielfeeds in [examples/sources.optin.toml](examples/sources.optin.toml).

OpenRouter steht optional nach ausdrücklicher Cloud-Freigabe zur Verfügung;
Einrichtung und übertragene Daten sind im Runbook beschrieben.

## Einstieg und Dokumentation

- [Quickstart (Englisch)](docs/QUICKSTART.md) — Agent-Einstieg und manueller Fallback
- [Runbook](docs/RUNBOOK.md) — Installation, Konfiguration, Betrieb
- [Quellen und Plugins](docs/SOURCES.md) — Feeds, Seiten und Parser ergänzen
- [Beispiele und Beispiel-Newsletter](docs/SAMPLE.md) · [Onboarding-Ablauf](docs/ONBOARDING.md)
- [Architektur](docs/ARCHITECTURE.md) und [ursprüngliches Konzept](docs/concept/UMSETZUNGSPLAN_LOKALE_APP.md)
- [Hermes-Integration](integrations/hermes/README.md) und [Auslieferung](packaging/README.md)
- [Tests](docs/TESTING.md), [Validierung](docs/VALIDATION.md) und [Roadmap](docs/ROADMAP.md)
- [Änderungen](CHANGELOG.md)

## Grenzen

- Einzelperson, lokal: Daten liegen in einem lokalen Verzeichnis mit SQLite;
  Mehrbenutzer- oder Gehostet-Betrieb ist nicht vorgesehen.
- Bewertungsqualität hängt vom lokal betriebenem Modell ab; unterstützt sind
  Strata, Ollama und LM Studio (Details je Backend im Runbook).
- Zeitplanung: Hermes Agent (empfohlen, `mode = "external"`) oder der
  Mitgelieferte Dienst `serve` — immer genau ein Scheduler aktiv.
- Verfügbarkeit der Feeds entscheiden die Anbieter; Quellenfehler werden pro
  Quelle gemeldet und nie stillschweigend auf andere Anbieter umgebogen.

## Lizenz und Sicherheitsmeldungen

Das Projekt steht unter der [MIT-Lizenz](LICENSE). Sicherheitsprobleme bitte als
[GitHub Issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new)
melden; Hinweise zum Umgang mit privaten Daten stehen in [SECURITY.md](SECURITY.md).
