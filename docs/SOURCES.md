# Eigene Quellen und private Parser

Das öffentliche Paket kennt Quellentypen, keine konkreten Anbieter. Jede neue
Konfiguration hat `sources = []`. Die lokale `config.toml` wird weder ins Paket
aufgenommen noch von Git verfolgt. Bestehende explizite Quellen funktionieren weiter;
`init` überschreibt sie nicht. Quellen-IDs für vorhandene Datenbestände beibehalten.

## Vorlagen und erste Quelle

`init` kopiert drei deaktivierte TOML-Beispiele und ein Parserbeispiel nach
`source_templates/` neben die Konfiguration. Kopiere den gewünschten Block in die
private `config.toml`. **Beim ersten Block die bisherige Zeile `sources = []`
entfernen**, da TOML denselben Schlüssel nicht zweimal definieren darf.
Die `.test`-Adressen sind absichtliche Platzhalter; eigene URL eintragen und erst
danach `enabled = true` setzen. Änderungen erfordern keinen Eingriff in den Kern.

```toml
[[sources]]
id = "meine_quelle"
name = "Mein Feed"
url = "https://example.test/feed.xml"
kind = "rss"
lang = "de"
enabled = false
rules = ""
```

RSS und Atom verwenden denselben Parser. Quellenregeln ergänzen das globale
Interessenprofil. Entferne einen Block oder setze `enabled=false`, um diese Quelle
auszuschalten. Die anderen Parserarten und die gespeicherte Historie bleiben bestehen.
Ohne aktivierte Quellen liefern `run` und `serve` Exit 2, `sources list` eine leere
Liste und `doctor` eine Quellenwarnung.

## Statische HTML-Seiten

Ein HTML-Block benutzt `kind="html"` und unmittelbar darunter beispielsweise:

```toml
[sources.html]
item_selector = "article"
title_selector = "h2"
link_selector = "h2 a[href]"
content_selector = ".summary"
date_selector = "time[datetime]"
date_attribute = "datetime"
```

`item_selector`, `title_selector` und `link_selector` sind erforderlich. Titel,
Link, optionaler Teaser und Datum werden innerhalb jedes Artikelblocks gesucht.
Mit `:scope` wird der Artikelblock selbst gewählt, etwa wenn `item_selector` bereits
ein `<a>`-Element auswählt. Links kommen aus `href`; das optionale Datumsattribut
ist standardmäßig `datetime`.
Relative Links beziehen sich auf die tatsächliche Antwortadresse nach Redirects.
Nicht interpretierbare oder zeitzonenlose Datumswerte bleiben unbekannt.

Ungültige Einzelartikel werden übersprungen; Artikelblöcke sind pro Antwort begrenzt.
Wenn kein gültiger Artikel gefunden wird, erscheint ein Quellenfehler. Unsichere
Links und die gemeinsame Übersichtsadresse werden nicht als Permalink übernommen.
Selektoren müssen gültiges CSS sein. JavaScript-Rendering, Browsersteuerung,
automatische Folgeseiten und Detailseiten-/Volltextabruf gehören nicht zu diesem Parser.

## Private Python-Parser

Die Beispieldatei `source_templates/custom_site.py.example` nach
`source_plugins/custom_site.py` kopieren und dort anpassen. Der Ordner liegt neben
der Konfiguration; ein anderer expliziter Ort ist über `[plugins].directory`
möglich. Private Ordner innerhalb eines Checkouts selbst in `.gitignore` erfassen,
wenn sie vom Standardnamen abweichen; niemals unter `src/` oder Paketressourcen ablegen.

```toml
[[sources]]
id = "meine_sonderquelle"
name = "Meine Sonderquelle"
url = "https://example.test/custom-news/"
kind = "plugin"
plugin = "custom_site"
lang = "de"
enabled = false
rules = ""
[sources.options]
category = "technology"
```

Der Pluginname ist ein einfacher Dateistamm ohne `.py`, Verzeichnisse oder Punkte.
Die Datei muss innerhalb des konfigurierten Pluginordners liegen; Symlinks dürfen
diesen Ordner nicht verlassen. Die maximale Dateigröße beträgt 1 MB.

Die Schnittstelle lautet:

```python
def parse(content: bytes, source: SourceConfig, limit: int) -> list[Article]: ...
```

Der Kern ruft die URL ab und übergibt die begrenzten Antwortbytes. `source.options`
enthält die optionalen privaten Parameter. Parser sollen ohne I/O beim Import und
Parsing arbeiten. Sie liefern höchstens `limit` echte `Article`-Objekte mit der
konfigurierten Quellen-ID, Titel und einem Artikelpermalink. Der Kern validiert und
normalisiert Rückgaben; technische Fehler werden nicht als Ablehnung gespeichert.

Plugins sind **vertrauenswürdiger lokaler Python-Code mit den Rechten des Prozesses**,
keine Sandbox. Feedtexte und Modellantworten können keine Plugins auswählen oder
installieren. Nur ausdrücklich konfigurierte, aktivierte und ausgewählte Plugins
werden ausgeführt. `doctor` liest die Dateien zur Prüfung, führt sie aber nicht aus.
Import-/Parserfehler erscheinen ohne privaten Fehlertext als Quellenfehler;
andere Quellen laufen weiter. Fehlende ausgewählte Dateien sind Konfigurationsfehler.

Wheel und natives Bundle unterstützen externe Parser mit Python-Standardbibliothek
und bereits gebündelten Bibliotheken, beispielsweise BeautifulSoup. Zusätzliche
Abhängigkeiten und relative Imports weiterer privater Module sind in dieser ersten
Schnittstelle nicht vorgesehen. Parserdateien werden nicht in den Anwendungsbuild
kopiert; neutrale Vorlagen werden dagegen mitgeliefert.

## Parseränderungen und Betrieb

Quellenkonfiguration und Plugin-Dateiinhalt bestimmen den Parserfingerprint.
Änderungen an Selektoren, Optionen oder Code invalidieren HTTP-Validatoren und den
Bewertungscache; bereits ausgegebene Artikel bleiben gegen erneute Ausgabe geschützt.
Der Bewertungsfingerprint gilt für das aktive Quellenprofil: Änderungen können auch
andere noch nicht ausgegebene Artikel erneut zur Bewertung zulassen.

Alle Schreiboperationen bleiben unter demselben Prozesslock, und CLI, Service und
Hermes verwenden denselben Kern. Nach einem Upgrade können geänderte Parserfingerprints
zur erneuten Bewertung bislang nicht ausgegebener Inhalte führen. Lokale URLs,
Plugin-Dateien, Profile und Daten werden nicht automatisch migriert oder überschrieben.
Historisches Konzept und Git-Historie werden durch diesen Umbau nicht bereinigt.
