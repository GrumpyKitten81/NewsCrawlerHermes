# Windows

Mit `scripts/render_service.py --platform windows ...` eine WinSW-Konfiguration
`newscrawler-local.xml` erzeugen. Einen bewusst gewählten, geprüften
[WinSW-Release](https://github.com/winsw/winsw/releases) als `newscrawler-local.exe`
(neben dieser XML, getrennt vom gleichnamigen App-Bundle) bereitstellen.
Die XML verweist auf den absoluten Programmpfad im App-Bundle. Dienstkonto,
Secret-Dateirechte und Strata-Erreichbarkeit vor Installation prüfen.

In einer administrativen Konsole im WinSW-Verzeichnis:

```powershell
.
ewscrawler-local.exe install
.
ewscrawler-local.exe start
.
ewscrawler-local.exe stop
.
ewscrawler-local.exe uninstall
```

Ein WinSW-Dienst ist ein echter Windows-Dienst; eine beliebige CLI nicht direkt
per `sc create` registrieren. Native App und Hermes sollten dasselbe Benutzer-/
Datenkonzept verwenden. WSL ist ein eigener Netzwerk-/Pfadkontext und darf nicht
parallel dieselbe SQLite-Datei verwenden. Restart/Recovery und Pfade mit Leerzeichen
auf dem Zielsystem abnehmen; Deinstallation erhält Nutzdaten.
