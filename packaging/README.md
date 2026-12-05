# Auslieferung

`uv build` erzeugt Wheel und Quelldistribution. `scripts/check_wheel.py` installiert
das Wheel samt gelockten Runtime-Abhängigkeiten in einer frischen Umgebung und
prüft CLI und Ressourcen außerhalb des Checkout-Verzeichnisses.

```sh
uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
```

Das Ergebnis liegt unter `dist/newscrawler-local/`, die Binärdatei heißt
`newscrawler-local` beziehungsweise `newscrawler-local.exe`. Das Bundle enthält
Konfigurations-/Profilvorlagen, SQL-Migration, Templates, Zeitzonendaten und
Paketmetadaten. Strata, Hermes und Modellgewichte bleiben getrennt.
Bundles müssen auf dem jeweiligen Zielsystem gebaut und geprüft werden.

Dienstdateien ohne Aktivierung erzeugen:

```sh
uv run --locked python scripts/render_service.py --platform linux --app /absoluter/pfad/newscrawler-local --config /absoluter/pfad/config.toml --logs /absoluter/logpfad --output /absoluter/neuer/vorlagenpfad
```

Für macOS `--platform macos`, für Windows `--platform windows` verwenden.
Die Pfade müssen zum jeweiligen Zielsystem gehören. Logverzeichnis mit passenden
Rechten vor dem Start anlegen, `mode="service"` setzen und andere Scheduler stoppen.
Siehe [Linux](linux/README.md), [macOS](macos/README.md), [Windows](windows/README.md)
und das [Runbook](../docs/RUNBOOK.md).
