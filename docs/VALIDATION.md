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

## Modell-Backends: LM Studio und Ollama

LM Studio (localhost:1234, Modell `qwen/qwen3.5-9b`) wurde real validiert:
`doctor --inference` (Erreichbarkeit über `/v1/models`-Fallback, Modellpräsenz,
strukturierte Probe) und ein vollständiger Lauf `run-67484d24…` mit drei
Opt-in-Quellen: 111 geladen, 111 bewertet, 32 relevant, 7 ausgewählt,
Newsletter `newsletter-0c542105…` gerendert, Exit 0. Dieses Backend verlangt
`output_mode = "json_schema"` (es lehnt `json_object` mit HTTP 400 ab — die
Fehlermeldung nennt jetzt `output_mode` als Stellschraube) und legt die
generierte Antwort vollständig in `reasoning_content` ab; akzeptiert wird das
nur bei gesamtfeldweiser Schema-Validierung. Authentifizierung: keines
(`require_api_key = false`).

Ollama wurde nachinstalliert und live validiert (Homebrew, Modell
`llama3.2:3b`, keyless, `validated_json`): `doctor --inference` ok
(`/v1/models`-Fallback, Modellpräsenz, strukturierte Probe). Im ersten
vollständigen Lauf kopierte das kleine Modell Artikel-IDs in 20er-Batches
nicht zuverlässig (Exit 30, Fehler pro Quelle gemeldet, Newsletter trotzdem
gerendert); mit `max_batch_articles = 5` blieb eine Quelle übrig, und ein
Wiederaufnahme-Lauf bewertete die offenen Artikel fehlerfrei fertig —
Abschlusslauf erfolgreich, alle 111 Artikel bewertet, Newsletter gerendert,
Exit 0.Kernbeobachtung: kleine Modelle brauchen kleine Batches; die
Fehlerprotokoll-/Wiederaufnahme-Strategie trägt das.

Strata bleibt regressionsgeprüft: identische Diagnose wie oben mit
`/health`-Modellnachweis und strukturierter Probe unter `validated_json`.

Alle acht RSS-/Atom-Quellen antworteten beim Live-Abruf erfolgreich. Je zwei echte
Einträge wurden als Offline-Fixtures mit Herkunft und SHA-256 abgelegt.
Die frühere HTML-Quelle Málaga (HTTP 403 / nicht erreichbar) ist entfernt; der
aktuelle Stand nutzt nur noch die acht Feeds.

Ein begrenzter Live-Lauf bewertete 16 echte Artikel, wählte sieben aus und erzeugte
HTML, Markdown und JSON. Nach einem während der Entwicklung gefundenen Templatefehler
wurde der Export ohne erneuten Crawl oder Inferenz aus dem Snapshot wiederhergestellt.
Ein anschließender frischer Kontrolllauf exportierte denselben Umfang erfolgreich.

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
  ausgeführt: Der wiederholte Abruf erzeugte keinen doppelten Digest. Kein Cronjob
  wurde angelegt oder aktiviert.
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

## Generische Quellentypen und private Parser (2026-12-05)

Dieser Umbau ersetzt die frühere öffentliche Anbieterauswahl durch leere Defaults.
Die oben beschriebenen Live-Prüfungen sind historische Nachweise; sie beschreiben
keine aktivierten Quellen einer Neuinstallation.

- Ruff, Formatprüfung und Mypy erfolgreich; 126 Standardtests unter Python 3.12.14
  auf macOS erfolgreich, ohne Netzwerkzugriff im Testprozess.
- RSS-/Atom-Fälle, mehrere statische HTML-Layouts, CSS-Validierung, relative und
  unsichere Links, fehlende Felder und sichtbare Quellenfehler geprüft.
- Private Parser aus externen Verzeichnissen, explizite Verzeichniskonfiguration,
  fehlende Dateien, Import-/Parserfehler, ungültige Rückgaben und nicht ausgeführte
  deaktivierte/unselektierte Plugins geprüft. Code- und Selektoränderungen setzen
  HTTP-Validatoren und den Bewertungsfingerprint zurück.
- Frische Initialisierung enthält keine Quellen. Deaktivierte Vorlagen werden
  exportiert; bestehende Konfigurationen, Profile und Vorlagen werden erhalten.
  `sources list` ist leer, `run` und `serve` ohne aktive Quellen liefern Exit 2.
- Wheel und Quelldistribution gebaut. Wheel in frischer Umgebung außerhalb des
  Checkouts installiert; native macOS-arm64-Anwendung ebenfalls außerhalb des
  Checkouts geprüft. Beide verarbeiteten je eine synthetische HTML- und Pluginquelle
  einschließlich Bewertung und Digestexport; Wiederholung erzeugte keinen Digest.
  Dazu lief nur ein temporärer Loopback-Server mit erfundenen Nachrichten und
  Inferenzantworten. Keine echte Quelle, Strata-Instanz oder SMTP-Zustellung benutzt.
- Paketarchive enthalten die neutralen Vorlagen, keine privaten Konfigurationen,
  Profile oder `source_plugins/`. Generierte lokale Vorlagen und Standardplugins
  sind von Git ausgeschlossen.
- Prüfsummen bestätigen unveränderte lokale `config.toml`, `profile.txt` und das
  historische Konzept. Die acht vorhandenen RSS-Quellen bestehen weiterhin und
  validieren gegen das neue Schema. Lokale Datenbanken wurden durch den Umbau nicht verändert oder
  migriert. Málaga wurde nicht neu konfiguriert; die Git-Historie blieb unverändert.

Windows-/Linux-Bundles sind mit diesem Umbau noch nicht lokal geprüft.
Webseitenunterstützung umfasst statisches HTML; JavaScript-Ausführung, Pagination
und Volltextabruf sind weiterhin nicht implementiert.

## CI- und Datenschutzkorrekturen (2026-12-06)

Der CI-Lauf für `86b0d45` scheiterte an der Ruff-Formatprüfung und am
bytegenauen Vergleich des Beispiel-Newsletters unter Windows. Der Renderer
schreibt nun explizit LF-Zeilenenden; die Formatabweichung ist korrigiert.
Zusätzlich werden rohe HTTP-400/422-Backendantworten nicht mehr in Fehlermeldungen
übernommen. Die Analyse bekannter Parameterhinweise liest höchstens 4096 Bytes.

Lokal bestanden Ruff, Formatprüfung, Mypy und 144 Offline-Tests einschließlich
Regressionen für LF-Bytes, bereinigte Backendfehler und begrenztes Fehlerlesen.
Wheel und Quelldistribution wurden gebaut; Beispiele und deutsche README sind
nun auch im Quellarchiv enthalten. Private Betreiberdateien sind ausgeschlossen.
Das installierte Wheel und das native macOS-arm64-Bundle bestanden die
synthetischen HTML-/Plugin-Prüfungen außerhalb des Checkouts. Kein Live-Abruf,
Modellaufruf oder Mailversand war Teil dieser Prüfung. Den plattformübergreifenden
Nachweis für den resultierenden Commit liefert der zugehörige GitHub-CI-Lauf.

Ein erneuter musterbasierter Scan der 251 lokal erreichbaren historischen
Dateistände samt Vergleich mit fünf lokalen Geheimniswerten ergab keine Treffer.
Die bereits dokumentierten Veröffentlichungspunkte aus Issue #1, insbesondere
die echten Feed-Dateien in älteren Commits, bleiben davon unberührt. Historie,
Sichtbarkeit, persönliche Konfiguration und Laufzeitdaten wurden nicht geändert.

Der folgende CI-Lauf für `d7e0d5f` bestätigte den reparierten Windows-Beispielvergleich,
zeigte jedoch zusätzlich Codepage-Fehler im neuen Hermes-Preflight. Dieser schreibt
JSON nun explizit in UTF-8 und verwendet unter Windows `Scripts/newscrawler-local.exe`
für Erkennung und Wrapperhinweise. Ein Regressionstest erzwingt `cp1252`, nutzt
einen Unicode-Pfad und prüft die App-Erkennung. Lokal bestehen damit 145 Offline-Tests.

## OpenRouter-Opt-in (2026-12-06)

Hermes besitzt eine explizit nutzbare `OPENROUTER_API_KEY`-Quelle. Eine lesende
OpenRouter-Authentifizierungsprüfung war mit HTTP 200 erfolgreich. Es wurde kein
Schlüsselwert kopiert oder ausgegeben; die normale lokale App-Konfiguration blieb
unverändert. Der Modellkatalog bestätigte JSON-/Schema-Unterstützung für das
anschließend verwendete Modell `google/gemini-3.1-flash-lite`.

`scripts/smoke_openrouter.py --allow-cloud --model google/gemini-3.1-flash-lite`
mit ausdrücklich benannter Hermes-Schlüsseldatei verarbeitete eine erfundene
Robotik-Nachricht und ein neutrales Testprofil über die reale OpenRouter-API:
ein Abruf aus einem lokalen HTTP-Fake, eine Bewertung, ein relevanter und
ausgewählter Artikel, erfolgreicher JSON-Newsletterexport, Exit 0. Die Datenbank
und Exporte lagen nur in einem temporären Verzeichnis. Kein echtes Feed, kein
persönliches Profil, kein SMTP und kein Scheduler wurden dafür verwendet.
Das Ausgabetokenlimit betrug 256 je Anfrage, Transport-Retries waren deaktiviert.
Dies bestätigt die technische Funktion, keine fachliche Qualitätsmetrik.

166 Offline-Tests sowie Ruff, Formatprüfung und Mypy bestanden. Zusätzliche
Vertragstests prüfen Cloud-Opt-in, Endpunktbegrenzung, getrennte Schlüsselquellen,
Schema-/Parametervertrag, Authentifizierungs-/Guthaben-/Modellfehler, HTTP-200-
Fehlerantworten, ausbleibende Redirects/Fallbacks, Cachewechsel sowie Wiederaufnahme
nach Cloud-Fehlern. Beide Pfade nutzen dieselbe Pipeline.

Claude und Codex sind auf diesem Rechner als CLI vorhanden; ein Prozessadapter
für deren Nutzung als Inferenzbackend ist nicht implementiert. Das ist keine
Voraussetzung für den auf OpenRouter begrenzten Umfang von Issue #6.

Wheel, Quelldistribution und natives macOS-arm64-Bundle wurden nach dem Umbau
gebaut. Das installierte Wheel und Bundle bestanden die synthetischen lokalen
HTML-/Plugin-Pipelineprüfungen außerhalb des Checkouts. Private Betreiberdateien
sind nicht im Quellarchiv enthalten. Auch die neuen/geänderten Dateien enthielten
beim exakten Vergleich mit den bekannten lokalen Geheimniswerten keinen Treffer.
