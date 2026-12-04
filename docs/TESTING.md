# Teststrategie

## Aktuelle Checks

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv run --locked pytest --cov --cov-report=term-missing
uv build
uv run --locked python scripts/check_wheel.py
```

CLI-Vertrag und Paketinstallation werden mit echten Unterprozessen geprüft.
Konfigurationstests decken ungültige Werte, unbekannte Felder, Secret-Redaktion
und Profilpfade unabhängig vom Arbeitsverzeichnis ab. `pytest-socket` sperrt
Netzwerkzugriff im Testprozess. Neue Fachtests verwenden gespeicherte Fixtures und
temporäre Ressourcen; keine privaten Profile oder echten Schlüssel einchecken.

CI führt Lint, Format und Typprüfung sowie Tests und einen Paketbuild aus.
Die Matrix enthält Python 3.12 für Linux/macOS/Windows und 3.13/3.14 für Linux.
Das gebaute Wheel wird zusätzlich in einer frischen Umgebung installiert und
außerhalb des Checkout-Verzeichnisses auf Einstiegspunkt und Ressourcen geprüft.
OS-Bundles und Live-Dienste sind damit noch nicht abgenommen.

## Erweiterung mit den Fachphasen

- `tests/unit/`: reine Parser, Identität, Prompt-/Antwortverträge, Rendering, Zeitfenster.
- `tests/integration/`: echte temporäre SQLite-Dateien, Prozesslocks, Wiederaufnahme,
  Exporte und Outbox; lokale Fake-Transporte statt externer Services.
- `tests/fixtures/`: nachvollziehbar gespeicherte RSS-/Atom-/HTML-Antworten und
  strukturierte Modellantworten mit Herkunft und Erfassungsdatum.
- Spätere Live-Tests separat mit `live` markieren und explizit freischalten.
  Echte Inferenz und Versand gehören nicht in Standard-CI.

Die vollständigen fachlichen Abnahmekriterien einschließlich Modellqualität,
DST, Parallelstarts, Backup/Restore und Migration stehen in Abschnitt 16 des
[Konzepts](concept/UMSETZUNGSPLAN_LOKALE_APP.md).
