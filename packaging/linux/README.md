# Linux

Mit `scripts/render_service.py --platform linux ...` eine systemd-Benutzer-Unit erzeugen.
Die Datei nach `~/.config/systemd/user/newscrawler-local.service` kopieren, dann:

```sh
systemctl --user daemon-reload
systemctl --user enable --now newscrawler-local
journalctl --user -u newscrawler-local -f
systemctl --user stop newscrawler-local
```

Betrieb ohne Login erfordert bewusst eingerichtetes User-Linger und eine ebenfalls
verfügbare Strata-Instanz. Systemdienste unter einem eigenen Dienstkonto separat
konfigurieren. Upgrade/Rollback und Datenrechte gemäß Runbook prüfen.
Deinstallation: Dienst stoppen/deaktivieren, Unit entfernen und daemon-reload;
Nutzdaten separat erhalten. Mindestdistribution/glibc je Bundle freigeben.
