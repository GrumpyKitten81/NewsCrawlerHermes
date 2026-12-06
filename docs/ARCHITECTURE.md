# Architektur

Ein installierbares Python-Paket im `src`-Layout, ein gemeinsamer Verarbeitungskern,
SQLite und eine maschinenlesbare CLI. Strata und Hermes bleiben extern verwaltet.
Der lokale Standardpfad benötigt keine Azure-, OpenAI- oder Google-Translate-SDKs.
Die Root-Struktur ist in [ADR 0001](adr/0001-python-package-at-repository-root.md) begründet.

| Modul | Verantwortung |
| --- | --- |
| `cli.py`, `settings.py`, `paths.py` | Bootstrap, TOML/Pydantic, explizite Überschreibungen und absolute lokale Pfade |
| `models.py`, `repository.py`, `migrations/` | Reine Verträge, SQLite-Transaktionen, Schema-ID/-Version/-Prüfsumme |
| `sources/` | Generischer Dispatcher, begrenzter HTTP-Transport, RSS-/Atom-/HTML-Parser und private Plugins |
| `inference/`, `evaluation.py`, `refinement.py` | Ein Strata-Client, strenge JSON-Verträge, Profil-/Promptfingerprint und Kuratierung |
| `pipeline.py` | Gemeinsamer restartfähiger Anwendungsfall |
| `delivery/`, `templates/` | Snapshot-Rendering, atomare Exporte, persistierte SMTP-Outbox |
| `runtime/` | OS-Locks, Gesamtdeadline, Scheduler, kontrollierte Worker-Prozesse und Diagnose |
| `maintenance.py` | Backup/Restore, Aufbewahrung und historischer Import |

## Verarbeitung und Wiederaufnahme

Unter dem exklusiven Verarbeitungslock: verwaiste Lauf-/Zustellzustände übernehmen,
überfällige Wartung ausführen, ausstehende Exporte/Zustellung bearbeiten, Quellen
abrufen und Daten vor Inferenz speichern. Anschließend offene Inhaltsversionen
bewerten, relevante Kandidaten kuratieren, Newsletter samt Mitgliedschaft und
Zustellaufträgen transaktional sichern und Dateien atomar exportieren.

HTTP-Validatoren werden erst nach erfolgreichem Parsing und Speicherung aktualisiert.
Eine 304-Antwort verhindert keine Bearbeitung bereits offener Bewertungen.
Keine SQLite-Transaktion wird über einen Netzwerkaufruf gehalten. WAL, Foreign Keys,
Busy-Timeout und kurze Transaktionen sind aktiv. Unbekannte Schemas oder veränderte
Migrationsprüfsummen werden abgewiesen. Vor zukünftigen Schema-Upgrades ist ein
Backup und eine neue Migration erforderlich; keine automatische Down-Migration.

Artikelidentität und Inhaltsversionen sind getrennt. Stabile Quellen-GUIDs werden
bevorzugt; kanonische URLs entfernen nur bekannte Trackingparameter. Quellenherkunft
bleibt erhalten. Exakt gleiche Titel-/Teaser-/Sprachkombinationen werden vor der
Inferenz auch über verschiedene URLs und Quellen zusammengeführt. Bereits in einem Newsletter enthaltene Artikel werden auch nach
Inhalts-/Profiländerung nicht automatisch erneut ausgegeben. Nicht ausgewählte
Kandidaten erhalten einen Kuratierungsnachweis; technische Fehler bleiben offen.
Historische Importe bleiben von automatischer Bewertung und Zustellung ausgeschlossen.

Der Evaluationscache enthält Profil, alle Quellenregeln, Promptversion, Endpoint,
Modellkennung, explizite `model_revision` und JSON-Modus. Änderungen an Gewichten
oder Laufzeit unter derselben Kennung durch eine neue `model_revision` in TOML
kennzeichnen; die App erfindet keinen automatisch ermittelten Gewichtefingerprint.
Profilinhalte und Schlüssel gelangen nicht ins normale Log.

## Fehler- und Sicherheitsmodell

Bewertung: `pending`, `relevant`, `irrelevant`, `error`. Lauf: `running`, `succeeded`,
`partial`, `failed`, `interrupted`. Newsletter: `ready`, `rendered`, `error`.
SMTP: `pending`, `sending`, `sent`, `failed`, `unknown`.

Lokale Inferenz bleibt der Standard. `provider="openrouter"` benötigt zusätzlich
`allow_cloud=true`, den fest begrenzten HTTPS-Endpunkt und einen dedizierten
Schlüssel. Derselbe API-Adapter und dieselbe Pipeline verarbeiten beide Pfade.
Es gibt keinen automatischen Wechsel zwischen lokaler Inferenz und Cloud.
Große UUIDs werden im Modellaufruf auf kurze temporäre IDs abgebildet und nach
strenger Prüfung zurückübersetzt. `reasoning_effort` wird nur bei expliziter
Konfiguration gesendet; die Beispielkonfiguration nutzt das lokal geprüfte `none`.
Ein absichtlich ausgewähltes dotenv-File wird ausschließlich nach dem benannten
Schlüssel durchsucht, ohne Shell-Ausführung oder Variablenexpansion. Es gibt keinen
Cloud-Fallback. Modellantworten müssen Typen, Felder und die erwartete ID-Menge
bestehen. Quellenlimits werden zusätzlich deterministisch erzwungen. Große
Kandidatenmengen werden budgetiert und mehrstufig kuratiert.

HTML nutzt Jinja2-Autoescaping und `nh3`, ohne Bilder oder aktive Inhalte. Artikel-URLs
müssen HTTP(S) sein. Markdown wird aus bereinigtem Text erzeugt. Atomare Exporte
stammen ausschließlich aus dem persistenten Snapshot, nicht aus einer neuen Inferenz.

## Service und Hermes

Der Service besitzt ein eigenes Scheduler-Lock und startet je Zeitfenster die CLI
als kontrollierten Worker. Dieser nutzt denselben Kern und dasselbe Verarbeitungslock.
Nach Stop/Timeout wird ausschließlich der eigene Worker beendet und eingesammelt.
Persistierte Zustände erlauben Wiederaufnahme nach einem harten Abbruch.

Zeitfenster verwenden UTC-Identitäten; Tageszeiten werden in der konfigurierten
IANA-Zeitzone berechnet. Nicht existierende DST-Zeiten entfallen, doppelte lokale
Zeiten laufen nur in ihrer ersten Ausprägung. Nach Ausfall wird höchstens der
jüngste verpasste Termin nachgeholt. Der erste Service-Start setzt einen Cursor;
`run_on_start=false` erzeugt dann keinen zusätzlichen Lauf.

Im Hermes-Modus läuft kein App-Scheduler. Ein eigenständiger Standardbibliotheks-Wrapper
überprüft JSON und Exit-Code, bleibt ohne Digest still und normalisiert Exit 20.
Hermes übernimmt Berichterstattung, nicht die fachliche Neubewertung.

## Quellentypen und private Konfiguration

Quellen sind standardmäßig leer. `config.toml` enthält die konkrete Auswahl;
`source_plugins/` neben der Konfiguration enthält ausdrücklich benannte private
Python-Parser. Beide bleiben außerhalb der Paketressourcen und von Git ignoriert.
Neutrale Vorlagen liegen als Paketressourcen vor und werden von `init` ohne
Überschreiben vorhandener Dateien nach `source_templates/` kopiert.

Der Dispatcher verarbeitet `rss`, `html` und `plugin`; die Pipeline enthält keine
Anbieterverzweigungen. HTML nutzt konfigurierbare CSS-Selektoren. Private Parser
implementieren `parse(content: bytes, source: SourceConfig, limit: int) -> list[Article]`.
Sie erhalten die Antwortbytes des gemeinsamen HTTP-Transports und sind vertrauenswürdiger
lokaler Code, keine Sandbox. Nur ausgewählte aktivierte Plugins werden ausgeführt;
`doctor` prüft Lesbarkeit/Fingerprint, ohne sie zu importieren.

Quellenkonfiguration und exakte Plugin-Bytes gehen in den Parserfingerprint ein.
Geänderte Parser invalidieren HTTP-Validatoren und den Bewertungsfingerprint;
Inhaltsidentität, bereits ausgegebene Artikel und Datenbankhistorie bleiben erhalten.
Für den übergreifenden Bewertungsfingerprint werden auch aktivierte, nicht ausgewählte
Plugins gelesen, aber nicht ausgeführt. Fehlende nicht ausgewählte Plugins blockieren
einen gezielten Lauf nicht. Selektoren und Plugin-Code sind nie Bestandteil normaler
Fehlermeldungen. Details: [Quellen und Plugins](SOURCES.md).

## Explizite OpenRouter-Inferenz

Der Provider ist Teil des Bewertungsfingerprints. OpenRouter verwendet ein explizites
Modell, strenge Parameterunterstützung, deaktivierte Anbieterfallbacks und die
Datenrichtlinie `data_collection="deny"`. API-Fehler, fehlende Modelle und
Guthabenprobleme werden sichtbar; technische Fehler bleiben wiederaufnehmbar.
Datentransfer, Kosten und der opt-in Live-Test sind im [Runbook](RUNBOOK.md) beschrieben.
Andere Cloud-Endpunkte und CLI-Inferenzadapter sind nicht implementiert.
