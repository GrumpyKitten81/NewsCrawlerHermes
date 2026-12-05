# Newsletter-Templates

`newsletter.html.j2` wird mit Jinja2-Autoescaping gerendert. Inhalte werden zusätzlich
mit `nh3` bereinigt, Bilder und aktive Inhalte entfernt und HTTP(S)-URLs validiert.
Templates, Default-Konfiguration und SQL-Migration werden als Paketressourcen ausgeliefert.
