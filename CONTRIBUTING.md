# Entwicklung

Mit `uv sync --locked --dev` einrichten. Die Basis ist Python 3.12; `uv.lock`
versioniert konkrete Abhängigkeiten. Module im `src`-Layout halten, neue Tests
unter `tests/unit/` oder `tests/integration/` ablegen.

Vor einem Commit die [Qualitätschecks](docs/TESTING.md) ausführen.
Optional `uv run --locked pre-commit install` aktivieren. Bei Dependency-Änderungen
`uv lock` ausführen, Tests wiederholen und `pyproject.toml` samt Lockdatei committen.
CI-Actions sind auf Commit-SHAs festgelegt und werden über Dependency-PRs aktualisiert.

Fachlogik bleibt vom Transport und von CLI/Service/Hermes getrennt. Keine I/O beim
Import oder in Datenmodellen; keine echten Netztests im Standardlauf. Änderungen
am CLI-Vertrag, Konfigurationsschema oder Verhalten in README, Runbook und
Changelog nachführen. Wesentliche Architekturentscheidungen als nächste ADR erfassen.

Eigene Schlüssel, Profile, Datenbanken, Newsletter und Logs nicht committen.
Keine Lizenz für fremden Altcode voraussetzen; Herkunft bei Übernahme prüfen.
