# NewsCrawlerHermes

Lokaler NewsCrawler für Strata und Hermes Agent. Geplant sind RSS-/Atom- und
HTML-Quellen, Bewertung und Kuratierung über die lokale Strata-API, SQLite sowie
Newsletter als HTML, Markdown und JSON. SMTP ist optional.

**Stand: Projektgrundgerüst, keine funktionsfähige Nachrichtenpipeline.**
Installierbares Python-Paket, Konfigurationsprüfung, Verzeichnisauskunft,
Offline-Tests und CI sind eingerichtet. Crawl, Inferenz, Datenbank, Newsletter,
Service und Hermes-Wrapper werden in den folgenden Phasen umgesetzt.

## Schnellstart

Voraussetzungen: Git, Python **3.12+** und [uv](https://docs.astral.sh/uv/getting-started/installation/)
**0.12.19 bis <0.13**. `.python-version` legt Python 3.12 als Entwicklungsbasis fest;
uv kann diese Version bei Bedarf installieren. Strata und Hermes sind für das
Grundgerüst noch nicht erforderlich.

```sh
git clone https://github.com/GrumpyKitten81/NewsCrawlerHermes.git
cd NewsCrawlerHermes
uv sync --locked --dev
uv run --locked newscrawler-local --help
uv run --locked newscrawler-local --version
uv run --locked newscrawler-local paths --json
uv run --locked newscrawler-local --config config.example.toml config check --json
```

Alternativer Einstieg: `uv run --locked python -m newscrawler_local --help`.
Die Befehle legen keine Nutzdaten an und kontaktieren keine Dienste.
`config check` prüft TOML und Schema; Profildatei, Schlüssel und Modellfähigkeiten
werden noch nicht geprüft. Erfolg ist keine Betriebsfreigabe.

## Konfiguration

`config.example.toml` und `profile.example.txt` sind versionierte Vorlagen.
Für eigene Einstellungen nach `config.toml` und `profile.txt` kopieren und
`[profile].file` anpassen. Diese lokalen Dateien sind in `.gitignore` erfasst.
Konfiguration mit dem globalen Parameter `--config` **vor** dem Unterbefehl angeben.
Relative Profilpfade beziehen sich auf das Verzeichnis der Konfigurationsdatei.

Aktuell wird ausschließlich die explizite TOML-Datei geladen. Unbekannte Felder
und externe Inferenz-Endpoints werden abgewiesen. Die geplante Priorität von
CLI-/Umgebungsüberschreibungen wird später ergänzt; `.env` wird nicht automatisch
geladen. Schlüssel gehören in `NEWSCRAWLER_STRATA_API_KEY`, sobald der Adapter
implementiert ist. Die Prüfung benötigt und liest noch keine Zugangsdaten.

## Entwicklung und Qualität

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv build
uv run --locked python scripts/check_wheel.py
```

Optional: `uv run --locked pre-commit install` für lokale Commit-Prüfungen.
Tests laufen standardmäßig ohne Netzwerkzugriff. CI prüft Python 3.12 auf Linux,
macOS und Windows sowie Python 3.13/3.14 auf Linux. Das ist die vorgesehene
Prüfmatrix; lokale Verifikation ersetzt keine ausgeführten Plattformjobs.
Lockdatei und `--locked` halten Installationen reproduzierbar, siehe
[uv-Dokumentation](https://docs.astral.sh/uv/concepts/projects/sync/).

## Aufbau

```text
src/newscrawler_local/  CLI, Einstellungen und vorbereitete Fachmodule
tests/                 Offline-Unit- und Integrationstests, Fixture-Ablage
docs/concept/          unverändertes ursprüngliches Umsetzungskonzept
docs/adr/              Architekturentscheidungen
docs/                  Architektur, Runbook, Teststrategie und Roadmap
integrations/hermes/   reservierter Integrationsbereich
packaging/             reservierte Plattformpaketierung
.github/               CI, Dependency-Updates und PR-Vorlage
```

## Dokumentation

- [Dokumentationsübersicht](docs/README.md)
- [Ursprüngliches Konzept](docs/concept/UMSETZUNGSPLAN_LOKALE_APP.md)
- [Architektur und aktueller Umfang](docs/ARCHITECTURE.md)
- [Betrieb und Fehlerbehebung](docs/RUNBOOK.md)
- [Teststrategie](docs/TESTING.md)
- [Implementierungsphasen](docs/ROADMAP.md)
- [Entwicklung](CONTRIBUTING.md) · [Änderungen](CHANGELOG.md) · [Sicherheit](SECURITY.md)

Das Konzept beschreibt einen separat analysierten Altbestand. Dessen Code,
Interessenprofil, Quelldateien und Datenbank liegen diesem Repository nicht bei.
Die damaligen Beobachtungen zu Strata und Bestandsdaten sind keine Prüfung dieses
neuen Projekts. [ADR 0001](docs/adr/0001-python-package-at-repository-root.md)
erläutert die daraus folgende Paketstruktur.
