# Auslieferung

`uv build` erzeugt Wheel und Quelldistribution. `scripts/check_wheel.py` installiert
das Wheel samt gelockten Runtime-Abhängigkeiten in einer frischen Umgebung und
prüft CLI und Ressourcen außerhalb des Checkout-Verzeichnisses.
Wheel- und Bundle-Prüfung führen außerdem die HTML-Pipeline und ein externes
privates Plugin gegen einen temporären Loopback-Testserver aus. Nachrichten und
Inferenzantworten sind synthetisch; Internet und echte Strata-Inferenz werden
dabei nicht verwendet.

```sh
uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
```

Das Ergebnis liegt unter `dist/newscrawler-local/`, die Binärdatei heißt
`newscrawler-local` beziehungsweise `newscrawler-local.exe`. Das Bundle enthält
Konfigurations-/Profilvorlagen, SQL-Migration, Templates, Zeitzonendaten und
Paketmetadaten. Strata, Hermes und Modellgewichte bleiben getrennt.
Konkrete Quellen und private Parser werden nicht eingepackt. `init` exportiert
deaktivierte Quellenbeispiele; private Parser bleiben neben der lokalen
Konfiguration in `source_plugins/`. Siehe [Quellen und Plugins](../docs/SOURCES.md).
Bundles müssen auf dem jeweiligen Zielsystem gebaut und geprüft werden.

```sh
uv run --locked python scripts/check_bundle.py
```

Dienstdateien ohne Aktivierung erzeugen:

```sh
uv run --locked python scripts/render_service.py --platform linux --app /absoluter/pfad/newscrawler-local --config /absoluter/pfad/config.toml --logs /absoluter/logpfad --output /absoluter/neuer/vorlagenpfad
```

Für macOS `--platform macos`, für Windows `--platform windows` verwenden.
Die Pfade müssen zum jeweiligen Zielsystem gehören. Logverzeichnis mit passenden
Rechten vor dem Start anlegen, `mode="service"` setzen und andere Scheduler stoppen.
Siehe [Linux](linux/README.md), [macOS](macos/README.md), [Windows](windows/README.md)
und das [Runbook](../docs/RUNBOOK.md).
