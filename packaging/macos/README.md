# macOS

Mit `scripts/render_service.py --platform macos ...` eine LaunchAgent-plist erzeugen.
Absolute App-, Konfigurations- und Logpfade verwenden. Das Logverzeichnis vorab anlegen.
Datei nach `~/Library/LaunchAgents/com.local.newscrawler.plist` kopieren.

```sh
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.local.newscrawler.plist
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.local.newscrawler.plist
```

Ein LaunchAgent läuft im Benutzerkontext. Login-unabhängiger Betrieb benötigt einen
separat eingerichteten LaunchDaemon und eine passende Strata-Laufzeit. Sleep/Wake
und Neustart müssen mit dem Modellserver gemeinsam geprüft werden. Das lokale
Bundle ist nicht signiert/notarisiert; reguläre Verteilung erfordert eine eigene
Signierungsentscheidung. Nutzdaten bei Entfernung der plist erhalten.
