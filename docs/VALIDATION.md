# Validierungsbericht

Stand: 5. Dezember 2026, macOS arm64, Python 3.12.14, Anwendung 0.2.0.
Die folgenden Nachweise betreffen diese lokale Entwicklungsumgebung.

## Automatisierte Prüfung

- 93 erfolgreiche Offline-Tests einschließlich realer SQLite-Dateien, echter Prozesslocks,
  Dienststart/-stop, DST, Wiederaufnahme, SMTP-Zuständen, Export und Backup/Restore.
- Ruff Lint/Format, mypy strict und Paketbuild.
- Wheel mit gelockten Runtime-Abhängigkeiten in einer neuen Umgebung installiert;
  Konsolenbefehl und Initialisierung außerhalb des Checkout-Verzeichnisses geprüft.
- PyInstaller-Verzeichnisbundle auf diesem Mac gebaut; Version, Konfiguration,
  Profil, Zeitzonendaten und SQL-Migration außerhalb des Checkouts geprüft.
  Zusätzlich liefen authentifizierte Strata-Diagnose und ein vollständiger
  Zwei-Artikel-Heise-Lauf mit erfolgreichem Newsletterexport über die native Binärdatei.
- CI- und Bundle-Workflows sowie lokale Dokumentationslinks geprüft.

Die GitHub-Workflows wurden vorbereitet, nicht von dieser lokalen Prüfung aus auf
Windows/Linux ausgeführt. Lokale Erfolge ersetzen keine Plattformfreigabe.

## Strata und Quellen

Die explizit freigegebene Schlüsselquelle war `~/.hermes/.env`, ausschließlich der
Eintrag `STRATA_API_KEY`. Es wurde kein Schlüsselwert kopiert oder ausgegeben.
`/health`, authentifiziertes `/v1/models` und eine strukturierte Completion waren
mit dem Modell `qwen3.8-flash-next-iq3_s` erfolgreich.

`validated_json` verwendet `response_format=json_object` plus lokale strenge
Pydantic- und ID-Validierung. Das bestätigt keine serverseitig erzwungene Grammatik.
Ein erster größerer Lauf mit den unkonfigurierten Thinking-Defaults zeigte
Strata-Fehler. Außerdem kopierte das Modell lange Datenbank-UUIDs in größeren
Antworten nicht zuverlässig. Kurze Anfrage-IDs mit exakter Rückabbildung und die
explizit geprüfte Option `reasoning_effort="none"` beseitigten diese Fehler im
20-Artikel-Test (20 vollständige gültige IDs, etwa 6,5 Sekunden). Die Datenbank-IDs
bleiben dabei unverändert. Keine stille Parameterentfernung und kein Cloud-Fallback.

Alle acht RSS-/Atom-Quellen antworteten beim Live-Abruf erfolgreich. Je zwei echte
Einträge wurden als Offline-Fixtures mit Herkunft und SHA-256 abgelegt.
Málaga antwortete mit HTTP 403. Der Parser wurde anhand mehrerer gezielt
konstruierter Artikelblöcke geprüft; ein aktueller erfolgreicher Málaga-Liveabruf
ist damit nicht nachgewiesen. Die App umgeht die Zugangssperre nicht und zeigt den
Quellenfehler an.

Ein begrenzter Live-Lauf bewertete 16 echte Artikel, wählte sieben aus und erzeugte
HTML, Markdown und JSON. Nach einem während der Entwicklung gefundenen Templatefehler
wurde der Export ohne erneuten Crawl oder Inferenz aus dem Snapshot wiederhergestellt.
Ein anschließender frischer Kontrolllauf exportierte denselben Umfang erfolgreich,
mit Málaga als sichtbar gemeldetem Teilausfall.

## Regulärer Datenumfang

Ein vollständiger Abruf legte 289 Artikel aus den acht erreichbaren Quellen ab.
Nach der gezielten Kompatibilitätskorrektur wurde dieser Bestand ohne erneuten
Crawl vollständig verarbeitet: 289 Bewertungen, 132 relevante Kandidaten,
neun ausgewählte Artikel, erfolgreiche HTML-/Markdown-/JSON-Ausgabe und Exit 0.
Der Verarbeitungslauf dauerte etwa 113 Sekunden. Die ursprünglichen technischen
Fehler bleiben in der Laufhistorie erhalten; offene Arbeit wurde nicht verworfen.

Die lokale Einrichtung liegt unter `config.toml`, `profile.txt`, `data/` und
`backups/initial-2026-12-05/`; diese Nutzdaten sind von Git ausgeschlossen.

## Altbestand und Datenwiederherstellung

Die vorhandene `../NewsCrawler/news_articles.db` wurde ausschließlich lesend geprüft
und in eine separate Testdatenbank importiert: 93 Datensätze, 93 importierbare
Identitäten, keine Duplikate. Die ursprüngliche Relevanzverteilung (40/53) blieb als
Legacy-Metadatum erhalten; sie wurde nicht als menschlich gelabelte Qualitätsreferenz
verwendet. Sechs unsichere Datumswerte wurden gemeldet. Alle Importe blieben historisch
und damit von automatischer neuer Zustellung ausgeschlossen.

Backup und Restore des Testbestands samt erzeugtem Newsletter, Profil und
Konfiguration waren erfolgreich. Manipulierte Sicherungen und Restore in vorhandene
Ziele werden abgewiesen. Das ursprüngliche Projekt und dessen Datenbank wurden nicht
verändert.

## Getrennte Freigaben

- Mindestens 100 echte, manuell gelabelte Artikel für Präzision/Recall; Werkzeug:
  `scripts/evaluate_reference.py`. Kein belastbarer Qualitätswert ohne dieses Set.
- Echte SMTP-Zustellung an einen ausdrücklich freigegebenen Testempfänger;
  die Zustandsmaschine wurde mit Fake-SMTP geprüft, es wurde keine Mail versendet.
- Hermes Agent v0.23.5: installierte Version und Cron-Optionen geprüft; Wrapper und
  Generator getestet. Der Wrapper wurde auch direkt gegen die konfigurierte App
  ausgeführt: Der wiederholte Abruf erzeugte keinen doppelten Digest und meldete
  den Málaga-Quellenfehler mit Exit 10. Kein Cronjob wurde angelegt oder aktiviert.
- Windows-/Linux-Bundles und echte Dienstinstallation; Reboot, Sleep/Wake,
  Betrieb vor Login und parallele Nutzung von Strata durch Hermes.
- Signierung/Notarisierung, definierter Betreiberkontakt und externe Backup-Aufbewahrung.

Die lokale Projektkonfiguration ist initialisiert, SMTP ist deaktiviert und es
wurde kein Hintergrunddienst oder Zeitplan aktiviert. Verbleibende Freigaben sind
in der [Roadmap](ROADMAP.md) von der Implementierung getrennt aufgeführt.

## Vorbereitung zur öffentlichen Veröffentlichung

MIT-Lizenz und Lizenzmetadaten ergänzt. Sicherheitsmeldungen erfolgen nach
Betreiberentscheidung über GitHub Issues, ausschließlich mit bereinigten Daten.
Die früheren echten Feed-Fixtures wurden im aktuellen Stand durch selbst erstellte
synthetische RSS-/Atom-Dateien ersetzt. Die Historie bleibt auf ausdrücklichen
Wunsch unverändert; ältere Commits enthalten die früheren Texte weiterhin.

Die Remote-CI deckte offene SQLite-Verbindungen sowie plattformabhängige
Testannahmen auf. Backup/Import schließen Verbindungen nun ausdrücklich; Tests
verwenden native, klar bezeichnete Zielplattformpfade. Neue Remote-Nachweise sind
am jeweiligen Commit in GitHub Actions zu prüfen.

Dependabot-Warnungen und automatische Sicherheitsupdates sind aktiviert.
CodeQL ist vorbereitet und läuft bei öffentlicher Sichtbarkeit. Secret Scanning
und Push Protection vor dem öffentlichen Betrieb in GitHub kontrollieren; es
werden keine kostenpflichtigen privaten Sicherheitsprodukte automatisch aktiviert.
Zum Prüfzeitpunkt waren keine Actions-Artefakte vorhanden. Die eingesehenen Logs
enthielten Runnerpfade und maskierte GitHub-Tokens, keine erkennbaren Klartextschlüssel.
