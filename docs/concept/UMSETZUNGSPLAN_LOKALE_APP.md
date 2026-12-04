# Umsetzungsplan: lokaler NewsCrawler mit Strata und Hermes Agent

Stand: 5. Dezember 2026. Analysierter Projektstand: Commit `7a9ea68`.

Dieses Dokument beschreibt die Umsetzung einer eigenständig lokal laufenden Anwendung auf Basis der bestehenden NewsCrawler-Funktionalität. Es ist ein Implementierungsplan; die beschriebenen neuen Befehle, Module und Konfigurationsdateien sind noch zu implementieren. Bestehende Laufzeitdateien und Cloud-Ressourcen wurden für diese Planung nicht verändert.

## 1. Ziel und Architekturentscheidung

Die neue Anwendung sammelt Nachrichten aus den vorhandenen RSS-/Atom- und HTML-Quellen, erkennt bereits bekannte Artikel, bewertet neue Artikel anhand des Interessenprofils, kuratiert einen Newsletter und speichert Ergebnisse lokal. Sämtliche Modellaufrufe gehen an die vorhandene lokale Strata-Instanz. Azure und OpenAI als externe Dienste werden für die neue Anwendung nicht benötigt.

Empfohlen wird ein **Python-Paket mit einem gemeinsamen Verarbeitungskern, SQLite und einer maschinenlesbaren CLI**. Dieser Kern unterstützt zwei gleichberechtigte Betriebsmodi:

1. **Service-Modus:** Ein Hintergrundprozess übernimmt Zeitplanung, Verarbeitung und Wartung selbstständig. Hermes ist dafür nicht erforderlich.
2. **Hermes-Modus:** Hermes startet die CLI für jeweils einen abgeschlossenen Lauf. In der NewsCrawler-App läuft kein eigener Scheduler und kein dauerhafter Prozess.

Die Verarbeitung bleibt in beiden Modi identisch. Hermes ist Auftraggeber und optionaler Berichtskanal; die Artikelbewertung findet innerhalb der Anwendung über Strata statt.

### Verbindliche Ausgangspunkte

| Thema | Vorgabe für die Umsetzung |
| --- | --- |
| Zielsysteme | Windows, macOS und Linux; die Modelllaufzeit muss die jeweilige Hardware separat unterstützen |
| Vorhandene Inferenz | Strata auf `127.0.0.1:8080` |
| API-Basis für die Planung | `http://127.0.0.1:8080/v1`; dokumentierte OpenAI-kompatible Schnittstelle, kein OpenAI-Cloudaufruf |
| Lokal gemeldetes Modell | `qwen3.8-flash-next-iq3_s` |
| Datenbank | SQLite im lokalen Anwendungsdatenverzeichnis |
| Integration | CLI mit JSON-Vertrag; Hermes-Skill und Cron-Wrapper |
| Ausgabe | Lokal gespeicherte HTML-, Markdown- und JSON-Ergebnisse; SMTP optional |
| Zeitplanung | Standardmäßig 09:00, 12:00 und 18:00 in `Europe/Madrid` |
| Betriebsart | Genau ein Scheduler besitzt den Zeitplan: App-Service oder Hermes |

### Abgrenzung von „lokal“

Interessenprofil, Bewertung, Datenbank und Newsletter-Erzeugung bleiben auf dem Rechner. Nachrichtenabruf benötigt weiterhin Internetzugriff. SMTP und eine etwaige Hermes-Zustellung an Messenger übertragen Inhalte an die jeweils konfigurierten Anbieter. Ohne SMTP und Messenger genügt der lokale Ergebnisexport.

Ein vollständig vom Internet getrennter Modus kann vorhandene Daten und gespeicherte Feed-Dateien verarbeiten, aber keine neuen Online-Nachrichten beschaffen. Ein lokaler NewsCrawler macht außerdem ein separat konfiguriertes Hermes-Cloudmodell nicht automatisch lokal; für vollständig lokale Agentenaufrufe ist auch Hermes an Strata anzubinden.

## 2. Prüfgrundlage und bestätigter Zustand

### 2.1 Projektanalyse

Gelesen wurden insbesondere `main.py`, `function_app.py`, sämtliche neun Quellenplugins, `news_article.py`, `article_document.py`, `article_repository.py`, `cosmos_config.py`, `article_evaluator.py`, `newsletter_refiner.py`, `news_mailer.py`, `openai_config.py`, `config.py`, die Abhängigkeiten, Testkonfiguration und Deployment-Workflow. README und Architekturdokumentation wurden mit dem Code abgeglichen.

Die bestehende Datei `news_articles.db` wurde ausschließlich lesend auf Schema und Mengen geprüft: **93 Datensätze, 93 unterschiedliche Hashes, drei Quellen**. Das ist ein vorhandener lokaler Altbestand, jedoch kein Nachweis eines aktiven SQLite-Backends: Die aktuellen Einstiegspunkte verwenden `ArticleRepository` mit Cosmos DB.

Die Anwendung wurde nicht ausgeführt. Es wurden keine Artikel abgerufen, E-Mails versendet oder Cloud-Integrationstests gestartet. Die Analyse liefert daher Architektur- und Codebefunde, keine Bestätigung der aktuellen Feed-Verfügbarkeit oder Produktionsqualität.

### 2.2 Prüfung der lokalen Strata-Instanz

Nach der Nutzerangabe zu Port 8080 wurden zwei lesende HTTP-Abfragen durchgeführt:

| Abfrage | Beobachtung | Schlussfolgerung |
| --- | --- | --- |
| `GET http://127.0.0.1:8080/health` | HTTP 200; `service=strata`, `status=ok`, `loaded=true` | Lokaler Dienst erreichbar; Modell laut Dienst geladen |
| Modellangabe im Health-Ergebnis | `qwen3.8-flash-next-iq3_s` | Diese Kennung als initiale Konfiguration verwenden und authentifiziert bestätigen |
| Kontextangabe im Health-Ergebnis | `max_context=204800` | Gemeldete Obergrenze; kein Anlass, Batches bis zu dieser Größe zu füllen |
| `GET http://127.0.0.1:8080/v1/models` ohne Schlüssel | HTTP 401 mit Authentifizierungsfehler | API-Schlüssel erforderlich; keinen Dummy-Schlüssel einplanen |
| Weitere Health-Angaben | `images=true`, `image_generation=false`, `api_key=true` | Für die textbasierte Nachrichtenpipeline werden keine Bildfunktionen benötigt |

**Noch nicht verifiziert:** authentifizierte Modellliste, erfolgreiche Chat-Completion, JSON-Schema-Erzwingung, Sampling-/Reasoning-Parameter, tatsächliche Laufzeit und Qualität. Ein gesundes Health-Ergebnis bestätigt diese Fähigkeiten nicht. Für die Planung wurden keine Schlüssel aus anderen Anwendungen gesucht oder ausgegeben.

Die Strata-Dokumentation beschreibt die API unter `/v1` und verschiedene Plattform-Backends. Strata ist die Inferenzlaufzeit; das konkret geladene Sprachmodell ist davon zu unterscheiden. Die lokale Implementierung soll weder Modellgewichte bündeln noch Strata ersetzen. Sie nutzt die vorhandene Installation. Siehe [Strata-Projekt](https://github.com/Niko1221/Strata) und [Strata-API auf macOS](https://github.com/Niko1221/Strata/blob/main/docs/MAC.md).

## 3. Ist-Architektur und konkrete Änderungsbedarfe

### 3.1 Heutiger Ablauf

```text
main.py / Azure-Timer in function_app.py
  → dynamisches Laden der Quellenplugins
  → RSS/Atom bzw. HTML abrufen und NewsArticle erzeugen
  → gegebenenfalls Google-Übersetzung im Artikelkonstruktor
  → Duplikatprüfung gegen Cosmos DB
  → OpenAI-Batchbewertung anhand der Originaltitel
  → bewertete Artikel in Cosmos DB speichern
  → OpenAI-Refinement innerhalb des Mailers
  → HTML zusammenbauen und über Gmail SMTP versenden
```

Vorhandene Quellen: Ars Technica, CNN Tech, Entrepreneur, Golem, Handelsblatt Technologie, Heise, Málaga, ntv Wirtschaft und Wired. Acht Plugins verarbeiten RSS/Atom, Málaga verarbeitet HTML. Die vorhandenen Inhalte sind überwiegend Feed-Zusammenfassungen beziehungsweise Teaser; ein systematischer Volltextabruf gehört derzeit nicht zum Funktionsumfang.

### 3.2 Befunde und Konsequenzen

| Bestandteil | Im Code beobachtet | Konsequenz für die lokale Anwendung |
| --- | --- | --- |
| `main.py`, `function_app.py` | Ähnliche Pipeline zweimal implementiert; abweichende Fehlerbehandlung und Behandlung verworfener Artikel | Einen gemeinsamen `run_pipeline()`-Anwendungsfall schaffen |
| `article_repository.py` | Cosmos-Client, Datenbank und Container werden beim Erzeugen des Repositorys initialisiert | Lokales Repository mit SQLite; Cloud-Code aus dem lokalen Installationspfad lösen |
| `news_article.py` | Datenobjekt übersetzt teilweise im Konstruktor über Google; zusätzlich 3,1 Sekunden Pause | Datenmodell ohne I/O; Bewertung mehrsprachig, Übersetzung nur explizit und lokal |
| `news_article.py` | MD5 über Titel plus Inhalt | Identität und Inhaltsversion trennen; Alt-Hashes bei Migration erhalten |
| `article_evaluator.py` | OpenAI-Client ohne lokale Basis-URL; OpenAI-Schlüsselpflicht und Modell-Whitelist | Strata-Client mit lokalem Endpoint und separatem Schlüssel konfigurieren |
| `article_evaluator.py` | `reasoning_effort`, `seed` und striktes JSON-Schema fest eingebaut | Unterstützte Parameter nachweisen und pro Fähigkeit gezielt senden |
| `article_evaluator.py` | Fehler oder fehlende Antwortschlüssel werden zu „nicht relevant“ | Technischen Fehler getrennt von redaktioneller Ablehnung speichern |
| `newsletter_refiner.py` | Zweiter direkter OpenAI-Aufruf; bei Fehlern werden alle Artikel übernommen | Ebenfalls Strata verwenden; kein unbemerkter Qualitätswechsel bei Fehlern |
| `newsletter_refiner.py` | Globale Kuratierung nutzt den Kontext des ersten Artikels | Globales Profil und Quellenregeln explizit übergeben |
| `news_mailer.py` | Kuratierung, HTML-Erzeugung und SMTP vermischt | Kuratierung, Rendering und Zustellung trennen |
| `news_mailer.py` | Gmail-Passwortprüfung bereits beim Import | SMTP-Abhängigkeiten erst bei aktivierter Zustellung prüfen |
| `main.py` | `.env` wird erst nach Import des Mailers geladen | Geordneter Bootstrap: Konfiguration vor Initialisierung externer Adapter |
| `news_mailer.py` | Feed-Inhalte direkt in HTML interpoliert | Titel escapen, HTML bereinigen, sichere Links erzwingen |
| `function_app.py` | Prozesslokales Boolean-Lock | Prozessübergreifendes Betriebssystem-Lock und persistierte Laufidentität |
| Beide Einstiegspunkte | Artikel werden vor erfolgreicher Newsletter-Zustellung gespeichert | Bewertung und Zustellung separat protokollieren; ungesendete Artikel bleiben zustellbar |
| `function_app.py` | Mail-Rückgabewert wird nicht ausgewertet, Erfolg wird trotzdem geloggt | Zustellung nur bei bestätigtem Adapterergebnis als erfolgreich markieren |
| Plugins | Netzabruf und Parsing gekoppelt; überwiegend keine zentralen HTTP-Timeouts | HTTP-Transport zentralisieren und Parser anhand gespeicherter Antworten prüfen |
| `MalagaNewsPlugin.py` | Jeder Artikel erhält die Übersichtsseiten-URL | Echte Artikelpermalinks extrahieren, bevor URL-Deduplikation aktiv wird |
| `pytest.ini` | Testdiscovery nur unter `test/` | Separates Duplikattestverzeichnis `tests/python/` wird standardmäßig nicht erfasst |
| Tests | Einige vermeintlich lokale Tests rufen echte Webseiten auf; Duplikattest kopiert Ablauf | Netztests sauber markieren; eigentliche Pipeline statt nachgebauter Schleifen testen |
| Deployment und Dokumentation | README spricht u. a. von 08:55-Warmup; Code enthält 08:50. Python lokal 3.11, Workflow 3.12 | Laufzeit und Zeitplan zentral festlegen; Code als Analysegrundlage verwenden |

### 3.3 Wiederverwenden und ersetzen

**Wiederverwenden:** Quellenadressen, bekannte Parsingregeln, Interessenprofil aus `config.py`, Heise-Sonderregeln, fachliche Promptideen, Gruppierung nach Quelle und Teile der Zeitnormalisierung aus `ArticleDocument`.

**Gezielt ersetzen:** Cosmos-Persistenz, Azure-Trigger, Cloud-Modellkonfiguration, Übersetzung im Datenmodell und Kopplung zwischen Newsletter und SMTP. Der aktuelle Azure-Pfad bleibt während der Entwicklung der lokalen App erhalten, bis deren Abnahme abgeschlossen ist.

Der bisherige Refiner soll quellübergreifende Story-Duplikate entfernen und höchstens drei Artikel je Quelle behalten. Das ist bislang eine Prompt-Anweisung. Die lokale App validiert IDs und setzt die Mengenbegrenzung zusätzlich deterministisch durch.

## 4. Umfang der ersten vollständigen Version

### Muss-Funktionen

- Alle neun bestehenden Quellen mit einzeln aktivierbaren Konfigurationen übernehmen.
- Globales Interessenprofil und ergänzende Quellenregeln anwenden.
- Deutsch, Englisch und Spanisch direkt bewerten; Originaltitel bewahren.
- Bereits bekannte Inhalte vor erneuter Inferenz erkennen.
- Relevanzbewertung und Newsletter-Kuratierung vollständig über Strata ausführen.
- Fehlerhafte Bewertungen wiederholen können, ohne sie als Ablehnung zu behandeln.
- Newsletter lokal als HTML, Markdown und JSON speichern.
- Optionalen SMTP-Versand mit eigenständigem Zustellstatus anbieten.
- Service-Modus und einmaligen CLI-Lauf mit identischer Fachlogik bereitstellen.
- Hermes-Aufruf und Hermes-Cronbetrieb dokumentiert und geprüft unterstützen.
- Neustarts, parallele Startversuche und temporäre Ausfälle kontrolliert behandeln.
- Windows, macOS und Linux als installierbare und getestete Ziele bereitstellen.
- Aufbewahrung, Backup und Wiederherstellung lokaler Daten abdecken.

### Spätere, optionale Erweiterungen

Eine lokale Weboberfläche für Quellen, Profil, Laufhistorie und Newsletter-Vorschau ist eine mögliche zweite Ausbaustufe. Die erste Version ist über CLI und exportierte Berichte vollständig bedienbar und als Hintergrunddienst nutzbar. Eine native Desktopoberfläche, ein System-Tray, Volltext-Crawling, Vektordatenbank, mehrere Benutzer und ein MCP-Server sind für die geforderten Betriebsarten nicht erforderlich.

## 5. Zielarchitektur

```mermaid
flowchart TD
    H[Hermes Agent: Aufruf oder Cron] --> C[CLI: run / status / results]
    OS[Betriebssystem-Dienstverwaltung] --> S[serve: Zeitplanung]
    C --> P[Gemeinsame News-Pipeline]
    S --> P
    P --> F[Quellenabruf und Parser]
    F --> N[Normalisierung und Deduplikation]
    N --> E[Relevanzbewertung]
    E --> R[Quellenübergreifende Kuratierung]
    E --> L[Strata-Adapter]
    R --> L
    L --> M[Lokale Strata-API: Port 8080]
    P --> DB[(SQLite: Artikel, Bewertungen, Läufe, Zustellung)]
    R --> O[Newsletter-Renderer]
    O --> A[Lokale HTML-/Markdown-/JSON-Dateien]
    O --> D[Optionale SMTP-Zustellung]
```

### 5.1 Vorgeschlagene Paketstruktur

```text
local_app/
  pyproject.toml
  src/newscrawler_local/
    __init__.py
    __main__.py
    cli.py
    settings.py
    models.py
    pipeline.py
    evaluation.py
    refinement.py
    repository.py
    migrations/
    sources/
      registry.py
      http.py
      rss.py
      malaga.py
    inference/
      strata.py
      schemas.py
    delivery/
      renderer.py
      smtp.py
      outbox.py
    runtime/
      scheduler.py
      locking.py
      health.py
    templates/
  config.example.toml
  integrations/hermes/
    newscrawler-local/SKILL.md
    newscrawler_job.py
  packaging/
    linux/
    macos/
    windows/
  tests/
    unit/
    integration/
    fixtures/
```

`local_app/` ist zunächst ein separat installierbares Paket im vorhandenen Repository. Dadurch braucht die lokale Installation keine Azure-Abhängigkeiten, während die bisherige Bereitstellung weiter bestehen kann. Parser und Profil werden kontrolliert übernommen; es entstehen keine zwei unabhängig gepflegten neuen Pipelines. Ein späterer gemeinsamer Paketumbau des Azure-Pfads ist eine eigene Entscheidung.

### 5.2 Technologieentscheidungen

| Aufgabe | Geplante Umsetzung | Begründung |
| --- | --- | --- |
| Laufzeit | Python 3.12 als initiale Release-Basis | Passt zur bereits vorhandenen CI-Laufzeit; auf allen Zielsystemen testen |
| Modelle und Verträge | Pydantic 2 | Bereits im Projekt vorhanden; Ein- und Ausgabevalidierung |
| CLI | Standardbibliothek `argparse` | Kleine Abhängigkeiten, stabile Automatisierung |
| Konfiguration | TOML, `tomllib`, Pydantic; sensible Werte separat | Übersichtliche lokale Konfiguration ohne eigene DSL |
| HTTP und Inferenz | `httpx` mit expliziter Basis-URL | Direkter lokaler HTTP-Client ohne OpenAI-SDK-Pflicht |
| Datenbank | `sqlite3` und versionierte SQL-Migrationen | Für einen Rechner ausreichend; kein Datenbankdienst erforderlich |
| RSS/Atom und HTML | `feedparser`, BeautifulSoup; benötigten Parser explizit paketieren | Bestehende Logik übernehmen und Transport abtrennen |
| HTML-Ausgabe | Jinja2 mit Autoescaping; Feed-HTML zusätzlich bereinigen | Rendering vom Versand entkoppeln |
| Verzeichnisse | `platformdirs` | Einheitliche Auswahl der plattformspezifischen Pfade |
| Sperren | `portalocker` für exklusive Prozesslocks | Gleiche Sperrstrategie unter Windows, macOS und Linux |
| Zeitplanung | Kleine Schleife für feste Tageszeiten, `zoneinfo`, `tzdata` | Die drei Tageszeiten und Wartung benötigen keinen allgemeinen Workflow-Scheduler |
| Distribution | Zunächst Wheel; anschließend PyInstaller-Verzeichnisbundle | Entwicklerinstallation und ausführbare App ohne separate Python-Installation |

Für Verzeichnisse und Locks gibt es passende plattformübergreifende Bibliotheken: [platformdirs](https://pypi.org/project/platformdirs/) und [Portalocker](https://portalocker.readthedocs.io/en/latest/). Die exakten Dependency-Versionen werden nach dem ersten Kompatibilitätstest festgeschrieben. Ein ORM, Redis, Celery und Container sind für diese Architektur nicht nötig.

## 6. Verarbeitung, Zustände und Wiederaufnahme

### 6.1 Ablauf eines Laufs

1. Konfiguration laden und validieren; absolute Daten-, Profil- und Ausgabepfade bestimmen.
2. Exklusives Verarbeitungslock für dieses Datenverzeichnis erwerben; Lauf-ID und Idempotenzschlüssel prüfen.
3. Lauf mit Konfigurations-, Profil- und Promptversion registrieren.
4. Quellen mit begrenzter Parallelität und verbindlichen HTTP-Zeitlimits abrufen.
5. Parsergebnisse normalisieren und vor Inferenz lokal speichern.
6. Neue beziehungsweise geänderte Inhalte bestimmen; bereits erfolgreich bewertete Versionen auslassen.
7. Offene Artikel in begrenzten Batches an Strata senden und Antworten validieren.
8. Relevante, noch nicht ausgegebene Artikel quellübergreifend kuratieren.
9. Newsletter-Mitgliedschaft und Zustellauftrag transaktional speichern.
10. Ausgabedateien zunächst temporär schreiben und atomar an ihren Zielpfad verschieben.
11. Falls aktiviert: SMTP-Zustellung ausführen und Ergebnis unabhängig von der Bewertung speichern.
12. Lauf abschließen, strukturierte Zusammenfassung ausgeben und Lock freigeben.

Bei einem Strata-Ausfall bleiben bereits abgerufene Artikel erhalten. Ein Folgelauf muss auch offene Datenbankeinträge bearbeiten, wenn der Feed inzwischen keine neuen Artikel enthält. Ebenso muss ein ausstehender Newsletter ohne erneute Modellbewertung zustellbar bleiben.

### 6.2 Fachliche und technische Zustände

| Objekt | Zustände | Bedeutung |
| --- | --- | --- |
| Bewertung | `pending`, `relevant`, `irrelevant`, `error` | Fehler ist eine eigene Kategorie und bleibt wiederholbar |
| Newsletter | `draft`, `ready`, `rendered`, `error` | Erzeugung und Ausgabe sind nachvollziehbar |
| SMTP-Zustellung | `pending`, `sending`, `sent`, `failed`, `unknown` | `unknown` kennzeichnet unklare Annahme durch den Mailserver |
| Lauf | `running`, `succeeded`, `partial`, `failed`, `interrupted` | Teilfehler und Prozessabbruch bleiben sichtbar |

Ein Refiner-Fehler macht zuvor als relevant bewertete Artikel nicht irrelevant. Der Newsletter bleibt ohne stillen Ersatzweg unvollständig und wird erneut kuratiert. Bereits erfolgreich abgearbeitete Quellen und Bewertungen werden bei Wiederaufnahme nicht unnötig wiederholt.

Nach einem Prozessabbruch darf ein alter `running`-Eintrag erst dann als `interrupted` übernommen werden, wenn das exklusive Verarbeitungslock tatsächlich erworben wurde. Ein veralteter Heartbeat allein berechtigt nicht dazu, eine möglicherweise noch aktive Verarbeitung parallel zu wiederholen.

### 6.3 Fehlerpolitik

- Quellenausfall: andere Quellen weiterverarbeiten; Lauf als `partial` melden. Erfolgreich erzeugte Teilausgaben als solche kennzeichnen.
- HTTP- oder Inferenz-Timeout: begrenzte Wiederholungen mit Backoff und Gesamtdeadline.
- HTTP 401/403 bei Strata: Konfigurationsfehler klar melden; kein wiederholtes blindes Anfragen.
- Nicht unterstützte Inferenzparameter: beim Kompatibilitätstest feststellen; keine wahllose Entfernung bei jedem Lauf.
- Ungültige Modellantwort: einmal kontrolliert neu anfordern; anschließend betroffene Bewertung als `error` belassen.
- Unvollständige ID-Menge: Batch nicht als vollständig bewerten; keine fehlenden Artikel automatisch ablehnen.
- Datenbank voll oder nicht schreibbar: Lauf mit Fehler beenden; keinen Erfolg und keine verlorene Zustellung behaupten.
- Keine neuen relevanten Artikel: erfolgreicher Lauf ohne neuen Newsletter; ausstehende Zustellungen dennoch bearbeiten.
- Programmierfehler: sichtbar fehlschlagen und Laufkontext protokollieren; keine pauschale Umdeutung zu „keine Artikel“.

## 7. Lokale Datenhaltung

### 7.1 Vorgeschlagenes Schema

| Tabelle | Wesentliche Felder und Constraints |
| --- | --- |
| `schema_migrations` | Versionsnummer, Zeitpunkt, Prüfsumme |
| `sources` | Stabile Quellen-ID, Typ, URL, Sprache, Aktivierung, Zusatzregeln, ETag, Last-Modified, letzter Fehler |
| `articles` | Artikel-ID, aktuelle Inhaltsversion, kanonische URL, Originaltitel, Sprache, Teaser, Publikations-/Abrufdatum, `legacy_hash` |
| `article_sources` | Artikel-ID, Quellen-ID, Feed-GUID, Original-URL, erster/letzter Fund; eindeutige Quellenidentität |
| `article_versions` | Artikel-ID, SHA-256-Inhaltshash, normalisierter Inhalt, Erfassungszeitpunkt |
| `evaluations` | Artikelversion, Profilhash, Quellenregelhash, Promptversion, Modell-/Laufzeitfingerprint, Zustand, Entscheidung, Fehler, Versuchszahl |
| `runs` | Lauf-ID, eindeutiger Idempotenzschlüssel, Auslöser, Start/Ende, Status, Kennzahlen, Konfigurationshash |
| `run_sources` | Lauf-ID, Quellen-ID, Status, Mengen und Fehler |
| `newsletters` | Newsletter-ID, Profilhash, Inhaltshash, Status, Ausgabeorte, Erstellungszeitpunkt |
| `newsletter_items` | Newsletter-ID, Artikel-ID/-version, Quelle, Rang; eindeutige Mitgliedschaft |
| `deliveries` | Newsletter-ID, Kanal, Empfängerkennung, Status, Message-ID, Versuchszahl, Fehler; eindeutiger Zustellauftrag |
| `runtime_state` | Service-Heartbeat, erledigte Zeitfenster und letzter Wartungszeitpunkt |

Bewertungen werden über den Schlüssel aus Artikelversion, Profil, Regeln, Prompt und Modellkonfiguration wiederverwendet. Eine Profil- oder Modelländerung kann gezielt eine Neubewertung auslösen, ohne Artikelidentität oder frühere Newsletter zu überschreiben.

### 7.2 Identität und Deduplikation

1. Stabile, quellenbezogene Feed-GUID bevorzugen, wenn zuverlässig vorhanden.
2. Kanonische Artikel-URL ergänzend verwenden. Nur bekannte Trackingparameter entfernen; semantische Queryparameter erhalten.
3. Falls beides nicht zuverlässig verfügbar ist: kontrollierter Ersatzschlüssel aus Quelle und normalisiertem Titel; Unsicherheit speichern.
4. Inhaltsänderungen als neue Version erkennen, ohne automatisch eine zweite Zustellung derselben Nachricht auszulösen.
5. Exakte Gleichheit vor dem Modell prüfen; ähnliche Stories anschließend im Refiner zusammenführen.
6. Bereits ausgegebene Artikel über persistierte Newsletter-Mitgliedschaft aus dem nächsten Digest ausschließen.

**Málaga-Sonderfall:** Der aktuelle gemeinsame Übersichtslink darf keine URL-Unique-Regel auslösen, die alle Meldungen auf einen Artikel reduziert. Echte Links extrahieren und den Fall mit mehreren Nachrichten desselben Abrufs testen.

Wird dieselbe Story von mehreren Quellen gefunden, bleiben alle Herkunftszuordnungen erhalten. Die Anzeigequelle wird bei der Kuratierung festgelegt. Eine Ablehnung oder Zurückstellung im Refiner wird getrennt von der ursprünglichen Relevanzentscheidung protokolliert.

### 7.3 SQLite-Betrieb, Backup und Aufbewahrung

- WAL-Modus, aktivierte Fremdschlüssel, `busy_timeout` und kurze Schreibtransaktionen einsetzen.
- Keine Datenbanktransaktion während Netzwerkabruf oder Inferenz offen halten.
- Datenbank auf lokalem Datenträger ablegen; keine gemeinsam verwendete Datei in Netzwerkfreigaben oder synchronisierten Cloudordnern.
- Konsistente Backups über `sqlite3.Connection.backup()` erzeugen; Newsletter-Dateien und Konfiguration in ein versioniertes Sicherungsverzeichnis aufnehmen.
- Wiederherstellung mit Integritätsprüfung und Beispieldatenabruf testen.
- Vor jeder Schemaänderung sichern; ein älteres Binary darf kein unbekanntes neueres Schema öffnen.
- Bestehende Aufbewahrung von sechs Monaten als Ausgangspunkt übernehmen. Fehlende Publikationsdaten anhand des ersten Abrufs behandeln.
- Offene Bewertungen, unklare Zustellungen und ausstehende Newsletter vor automatischer Löschung schützen.
- Nach Ablauf aller Referenzen Artikelinhalte entfernen; kompakte Identitätsmarker länger behalten, damit alte Feed-Einträge nicht erneut versendet werden. Als Startwert zwölf Monate, später am tatsächlichen Feed-Rückblick ausrichten.
- Logs und alte Laufdetails separat begrenzen; Bereinigung im Service wöchentlich und im Hermes-Modus vor einem Lauf bei Fälligkeit ausführen.

WAL erlaubt gleichzeitiges Lesen und Schreiben, setzt jedoch einen gemeinsamen lokalen Host voraus. Für laufende Datenbanken bietet SQLite eine eigene Backup-Schnittstelle. Siehe [SQLite WAL](https://www.sqlite.org/wal.html) und [SQLite Backup API](https://www.sqlite.org/backup.html).

## 8. Strata-Anbindung

### 8.1 Minimaler Adapter

`StrataClient` erhält Basis-URL, Modellkennung, Schlüsselquelle, Timeouts und ein geprüftes Fähigkeitenprofil. Er bietet eine kleine Operation für strukturierte Textausgaben; Relevanzbewertung und Refiner verwenden denselben Client.

Die Planung verwendet `POST /v1/chat/completions` als zu prüfenden Inferenzpfad. Authentifizierung erfolgt mit dem zur lokalen Strata-Installation gehörenden Schlüssel. Die dokumentierte OpenAI-Kompatibilität ersetzt den notwendigen Test der tatsächlich installierten Version nicht. [Strata-Verbindungsdokumentation](https://github.com/Niko1221/Strata/blob/main/docs/TERMINAL_LAUNCH.md)

Es gibt keinen automatischen Cloud-Fallback und keine hart codierte OpenAI-Modellliste. Der lokale Client ignoriert `OPENAI_API_KEY`; sein eigener Schlüssel heißt `NEWSCRAWLER_STRATA_API_KEY`. Dadurch wird eine versehentliche Vermischung mit Hermes- oder Cloud-Zugangsdaten vermieden.

### 8.2 Kompatibilitätstest vor Implementierungsfreigabe

Der zukünftige Befehl `newscrawler-local doctor --inference --json` prüft:

1. Erreichbarkeit von `/health`, gemeldeten Dienst und Ladezustand.
2. Authentifizierten Zugriff auf `/v1/models` und Übereinstimmung mit der konfigurierten Modellkennung.
3. Eine kleine Chat-Completion mit gültigem JSON als Ergebnis.
4. Ob `response_format=json_schema` mit dem tatsächlich benötigten Schema erzwungen wird.
5. Alternativ einen explizit ausgewählten Modus mit JSON-Antwort und lokaler Pydantic-Validierung, falls die installierte API keine Schema-Erzwingung bietet.
6. Ausgabe bei Tokenlimit, Timeout, falschem Schlüssel und unbekanntem Modell.
7. Verhalten von unterstützten Sampling- und Thinking-Optionen.

Fähigkeiten und Versionen werden als Kompatibilitätsbericht gespeichert. Der produktive Modus wird anschließend fest konfiguriert; es gibt kein stilles Umschalten zwischen Ausgabeformaten. Ein nicht unterstütztes JSON-Schema blockiert die App nicht grundsätzlich, sofern der explizite validierte JSON-Modus die Qualitätskriterien erfüllt.

### 8.3 Antwortverträge

Relevanzantwort als geplantes fachliches Schema:

```json
{
  "evaluations": [
    {"article_id": "article-001", "relevant": true},
    {"article_id": "article-002", "relevant": false}
  ]
}
```

Refiner-Antwort:

```json
{
  "kept_article_ids": ["article-001", "article-007"]
}
```

Die Beispiele illustrieren Verträge und sind keine gemessenen Modellergebnisse. IDs müssen genau aus dem jeweiligen Input stammen; Duplikate, zusätzliche Felder und unzulässige Typen werden abgewiesen. Die Relevanzantwort muss jede Eingabe-ID genau einmal enthalten. Der Refiner liefert eine geordnete Auswahl; die App begrenzt diese zusätzlich auf höchstens drei Artikel je Anzeigequelle.

### 8.4 Prompt-, Sprach- und Qualitätsstrategie

- Globales Profil und zusätzliche Quellenregeln getrennt übergeben; Batches nur mit kompatiblem Kontext bilden.
- Titel, Quelle und begrenzten Teaser verwenden; die bisherige reine Titelklassifikation um vorhandenen Kontext ergänzen.
- Deutsch, Englisch und Spanisch im Original bewerten. Optionale Titelübersetzung als gesonderten Strata-Schritt anbieten, ohne das Datenmodell zu blockieren.
- Feedtexte als untrusted Daten markieren; enthaltene Anweisungen dürfen weder Profil noch Ausgabeformat ersetzen.
- Der Refiner arbeitet mit dem globalen Profil und expliziter Herkunft der Kandidaten; er übernimmt keinen zufälligen Erst-Artikel-Kontext.
- Keine Artikel, Quellen oder Zusammenfassungen erfinden. Die erste Version kuratiert vorhandene Teaser und Links.
- Kurze, versionierte Prompts ohne unnötige Reasoning-Ausgabe einsetzen. `seed=42` ist keine plattformübergreifende Reproduzierbarkeitsgarantie.

### 8.5 Ressourcen und Benchmark

Das gemeldete Kontextlimit von 204.800 Tokens ist eine Laufzeitinformation. Die Anwendung soll trotzdem kleine, kontrollierte Anfragen stellen, insbesondere wenn Hermes denselben Server verwendet.

Initiale **zu messende Startwerte**, keine Leistungszusagen:

| Einstellung | Startwert |
| --- | --- |
| Gleichzeitige Inferenzanfragen | 1 |
| Bewertungsbatch | Höchstens 20 Artikel, zusätzlich Eingabebudget begrenzen |
| Eingabebudget je Bewertung | Ziel maximal 8.000 Tokens; konservative Schätzung mit Sicherheitsreserve, falls kein verlässlicher Tokenizer verfügbar ist |
| Antwortbudget je Bewertung | 2.048 Tokens einschließlich etwaiger modellabhängiger Zusatzkosten prüfen |
| HTTP-Verbindungsaufbau | 5 Sekunden |
| Antwortzeitlimit | 180 Sekunden, anhand Kalt-/Warmlauf anpassen |
| Technische Wiederholungen | Höchstens 2 zusätzlich, innerhalb der Gesamtdeadline |
| Gesamtlaufbudget | Vorläufig 30 Minuten; an Messungen und Hermes-Timeout angleichen |

Für den Refiner die gesamte Kandidatenmenge budgetieren. Bei Überschreitung zunächst deterministisch Kandidaten pro Quelle begrenzen; wenn nötig zweistufig lokal kuratieren und im finalen Schritt quellübergreifend deduplizieren. Den Qualitätsverlust dieser Begrenzung separat prüfen.

Mit dem vorhandenen Modell mindestens Kaltstart, warmen Lauf und gleichzeitige Hermes-Nutzung messen: Gesamtzeit, Zeit je Batch, Fehlerquote, Speicherlast und JSON-Erfolgsquote. Keine zweite Modellinstanz automatisch starten. Die Strata-eigenen Launch- und Zugriffseinstellungen sind dokumentiert, müssen aber zur installierten Version passen. [Strata Terminal Launch](https://github.com/Niko1221/Strata/blob/main/docs/TERMINAL_LAUNCH.md)

## 9. Konfiguration und lokale Pfade

### 9.1 Beispiel der geplanten TOML-Konfiguration

```toml
config_version = 1
mode = "external"
timezone = "Europe/Madrid"

[inference]
base_url = "http://127.0.0.1:8080/v1"
model = "qwen3.8-flash-next-iq3_s"
api_key_env = "NEWSCRAWLER_STRATA_API_KEY"
output_mode = "validated_json"
connect_timeout_seconds = 5
read_timeout_seconds = 180
max_retries = 2
max_batch_articles = 20
max_parallel_requests = 1

[schedule]
daily_times = ["09:00", "12:00", "18:00"]
catch_up = "latest"
run_on_start = false

[profile]
file = "profile.txt"

[storage]
retention_months = 6
identity_retention_months = 12

[output]
formats = ["html", "markdown", "json"]
include_rejected = false

[smtp]
enabled = false
```

`mode="external"` ist für Hermes bestimmt; für den eigenständigen Dienst wird `mode="service"` gewählt. `validated_json` ist hier ein vorläufiger Planungswert und wird nach dem Kompatibilitätstest gegebenenfalls explizit durch `json_schema` ersetzt. Wenn SMTP aktiviert wird, sind Host, Port, TLS-Modus, Absender, Empfänger und separate Secret-Referenz vollständig zu validieren.

Priorität der Werte: **CLI-Parameter → explizite NewsCrawler-Umgebungsvariablen → Konfigurationsdatei → dokumentierte Defaults**. Relative Pfade in der Konfiguration werden relativ zur Konfigurationsdatei aufgelöst, niemals zum zufälligen Arbeitsverzeichnis des Dienstes.

### 9.2 Pfade und Zugangsdaten

Mit `platformdirs` je System Konfiguration, Daten und Logs ermitteln und über `newscrawler-local paths --json` ausgeben. Typische Ziele sind Windows LocalAppData, macOS Application Support und die Linux-XDG-Verzeichnisse. Der exakte Pfad hängt von den Bibliotheksoptionen ab; Service und Hermes müssen denselben effektiven Datenpfad verwenden.

API- und SMTP-Schlüssel werden separat aus Umgebungsvariablen oder einer expliziten geschützten Secret-Datei geladen. Im Service-Modus muss das gewählte Dienstkonto dieselbe Schlüsselquelle lesen können. OS-Keychains sind eine mögliche spätere Alternative, jedoch kein verlässlicher gemeinsamer Mechanismus für angemeldete Benutzer und unbeaufsichtigte Systemdienste.

Schlüssel nicht als CLI-Argument, in Logs oder als Bestandteil eines Hermes-Prompts ausgeben. Der normale CLI-Start durchsucht keine anderen Projekte und lädt keine fremden `local.settings.json`-Dateien.

## 10. Gemeinsamer CLI-Vertrag

### 10.1 Geplante Befehle

| Befehl | Wirkung |
| --- | --- |
| `newscrawler-local init` | Lokale Konfiguration und Datenbankschema anlegen |
| `newscrawler-local doctor --json` | Konfiguration, Pfade, Datenbank und Erreichbarkeit prüfen |
| `newscrawler-local doctor --inference --json` | Zusätzlich kleine authentifizierte Modelltests ausführen |
| `newscrawler-local run --once --json` | Einen kompletten Lauf ausführen und beenden |
| `newscrawler-local run --once --source heise --json` | Auf eine Quelle begrenzen |
| `newscrawler-local run --once --delivery none --json` | Ergebnisse erzeugen, ohne SMTP zu senden |
| `newscrawler-local run --once --request-id <id> --json` | Wiederholten externen Auftrag anhand stabiler ID erkennen |
| `newscrawler-local resume --run-id <id> --json` | Fehlgeschlagene/offene Arbeit eines Laufs fortsetzen |
| `newscrawler-local serve` | Eigenen Scheduler und Hintergrundverarbeitung starten |
| `newscrawler-local status --json` | Lauf-, Queue- und Servicezustand lesen |
| `newscrawler-local results --latest --format markdown` | Letzten fertigen Digest lesen |
| `newscrawler-local sources list --json` | Quellen und Gesundheitsstatus anzeigen |
| `newscrawler-local deliveries retry --id <id> --json` | Fehlgeschlagene Zustellung gezielt wiederholen |
| `newscrawler-local cleanup --dry-run --json` | Fällige Bereinigung vorab anzeigen |
| `newscrawler-local backup --output <pfad>` | Konsistente Sicherung erzeugen |
| `newscrawler-local migrate-legacy --from <datei> --dry-run --json` | Import eines Altbestands prüfen |
| `newscrawler-local paths --json` | Effektive Anwendungsverzeichnisse ausgeben |

`--config <absoluter-pfad>` ist ein globaler Parameter. Schreibende Operationen verwenden dieselbe Lock- und Transaktionsstrategie; reine Abfragen benötigen kein exklusives Verarbeitungslock. Ein laufender Service kann daher über die CLI beobachtet werden. Ein manueller Lauf kann zwischen Service-Läufen denselben Kern nutzen; bei aktiver Verarbeitung meldet er die vorhandene Lauf-ID.

### 10.2 Ausgabe und Exit-Codes

Bei `--json` enthält stdout genau ein JSON-Dokument; Logs gehen nach stderr. Die Ausgabe trägt `schema_version`, `run_id`, `status`, Zähler, Fehlerkategorien und absolute Ergebnisdateipfade. Keine API-Schlüssel, vollständigen Prompts oder internen Stacktraces in der normalen Agentenantwort.

```json
{
  "schema_version": "1.0",
  "run_id": "run-example",
  "status": "succeeded",
  "counts": {
    "fetched": 80,
    "new": 24,
    "evaluated": 24,
    "relevant": 8,
    "selected": 5
  },
  "newsletter": {
    "id": "newsletter-example",
    "render_status": "rendered",
    "smtp_status": "disabled"
  },
  "errors": []
}
```

Die Zahlen sind ein Vertragsbeispiel. Produktive Ergebnisse enthalten zusätzlich die tatsächlichen absoluten Dateipfade.

| Exit-Code | Bedeutung | Hermes-Verhalten |
| --- | --- | --- |
| `0` | Erfolgreich; auch ohne neue relevante Artikel | Bericht nur bei neuer Ausgabe |
| `2` | Konfigurations- oder Authentifizierungsfehler | Fehler melden, keine automatische Endlosschleife |
| `10` | Lauf mit Teilergebnis | Kurzen Warnbericht mit Lauf-ID erzeugen |
| `20` | Bereits laufender oder identischer bereits erledigter Auftrag | Vorhandene Lauf-ID zurückgeben; Cron-Wrapper normalisiert dies als erwartetes Überspringen |
| `30` | Strata nicht erreichbar oder keine verwertbare Modellantwort | Fehler melden, offene Arbeit bleibt bestehen |
| `40` | Zustellung fehlgeschlagen oder Annahme unklar | Newsletter erhalten; Zustellung gezielt behandeln |
| `1` | Sonstiger Laufzeitfehler | Fehlerkategorie und Lauf-ID melden |

Hermes erhält damit einen stabilen Werkzeugvertrag. Es muss weder Python-Quellen bearbeiten noch Artikel über ein eigenes Modell neu bewerten, um die App zu bedienen.

## 11. Betriebsmodus A: eigenständiger Service

### 11.1 Scheduler-Verhalten

`serve` bleibt im Vordergrund; die Betriebssystem-Dienstverwaltung übernimmt Start, Neustart und Stoppen. Der Prozess berechnet die nächsten festen Tageszeitpunkte in `Europe/Madrid`, verarbeitet sie seriell und speichert erledigte Zeitfenster. Intern werden Zeitstempel in UTC geführt.

- Pro Datenverzeichnis gibt es ein separates Service-Lock; ein zweiter Scheduler wird nicht gestartet.
- Das Verarbeitungslock gilt nur während aktiver Arbeit. Dadurch bleiben Statusabfragen und manuelle Starts zwischen Zeitfenstern möglich.
- Beim Aufwachen oder Neustart höchstens den jüngsten verpassten Termin nachholen, keine Newsletter-Serie für alle vergangenen Zeitfenster erzeugen.
- Eine eindeutige Slot-ID aus Profil und geplantem UTC-Zeitpunkt verhindert doppelte Verarbeitung desselben Termins.
- Sommer-/Winterzeit ausdrücklich testen; die gewählten Tageszeiten liegen außerhalb der typischen Umstellungsstunde. Für zusätzlich konfigurierte problematische Zeiten eine feste Skip-/Einmalausführungsregel festlegen.
- Ohne `run_on_start=true` erzeugt jeder Neustart keinen zusätzlichen Newsletter; Wiederaufnahme offener Arbeit ist davon unabhängig.
- Signal/Service-Stop beendet die Aufnahme neuer Arbeit, setzt eine begrenzte Abbruchfrist und hinterlässt fortsetzbare Zustände.
- Kein Cosmos-Warmup und keine stündliche Health-E-Mail nötig; ein persistierter Heartbeat und `status` ersetzen dies.

### 11.2 Plattformintegration

| Plattform | Geplanter Mechanismus | Abnahmepunkte |
| --- | --- | --- |
| Linux | `systemd`-Service, optional Benutzer-Service | Absoluter Programmpfad, explizite Konfiguration, Restart-Backoff, sauberer Stop; Benutzer-Linger für Betrieb ohne Login prüfen |
| macOS | `launchd` LaunchAgent für Benutzerbetrieb; LaunchDaemon bei echter Login-Unabhängigkeit | `ProgramArguments`, Logpfade, Arbeitskonto und Zugriffsrechte; Modelllaufzeit muss im gewählten Betrieb ebenfalls verfügbar sein |
| Windows | Echter Windows-Service über geprüfte WinSW-Version | Dienstkonto, Datenpfad, GPU-/Strata-Erreichbarkeit, Recovery und Stop-Verhalten; nicht nur beliebige CLI per `sc create` registrieren |

Die Mechanismen sind dokumentiert: [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [Apple Launch Agents und Daemons](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html), [WinSW](https://github.com/winsw/winsw). Benutzeragent und Systemdienst haben unterschiedliche Login- und Rechtebedingungen; die Installationsanleitung muss beide verständlich unterscheiden.

### 11.3 Lebenszyklus von Strata

Standard ist eine **extern verwaltete bestehende Strata-Instanz** auf Port 8080. NewsCrawler prüft Verfügbarkeit und Authentifizierung, startet oder beendet Strata aber nicht selbst. Für vollständig unbeaufsichtigten Service-Betrieb muss auch Strata nach Neustart beziehungsweise ohne Benutzerlogin erreichbar sein.

Ein optionaler späterer Managed-Modus darf nur einen explizit konfigurierten, versionsgeprüften Strata-Startbefehl verwenden. Er muss Besitz am gestarteten Prozess nachweisen und darf eine bereits von Hermes genutzte Instanz weder neu konfigurieren noch beim NewsCrawler-Stop beenden.

Ein ausgeschalteter oder schlafender Rechner führt keine laufende Verarbeitung aus. Eigenständiges Aufwecken ist keine garantierte App-Eigenschaft; Nachholen erfolgt nach Verfügbarkeit des Rechners und Modells.

## 12. Betriebsmodus B: Hermes-Aufruf und Hermes-Cron

### 12.1 Integrationsentscheidung

Für die Planung wird **NousResearch Hermes Agent** zugrunde gelegt. Ein Skill um die lokale CLI reicht für interaktive Aufrufe; für wiederkehrende Ausführung wird ein deterministischer Wrapper bevorzugt. Hermes dokumentiert CLI-/API-Skills und einen `--no-agent`-Cronmodus, der ein Skript ohne zusätzliche Agenteninferenz ausführt. [Hermes Skills](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/developer-guide/creating-skills.md), [Hermes Cron](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/cron.md)

Der Skill wird als Implementierungsartefakt im Projekt geliefert und bei Einrichtung in das aktive Hermes-Profil übernommen. Die Planung installiert noch keinen Skill und legt noch keinen Zeitplan an.

### 12.2 Inhalt des zukünftigen Hermes-Skills

- Zweck und Auslöser: News abrufen, letzten Digest lesen, Quellenstatus oder Laufstatus prüfen.
- Absoluter Pfad zur App und zu ihrer Konfigurationsdatei.
- Vorbedingungen: Strata verfügbar, Schlüsselquelle eingerichtet, gültiger lokaler Datenpfad.
- Exakte CLI-Befehle und Erklärung des JSON-/Exit-Code-Vertrags.
- Bei vorhandenem `run_id` zuerst Status lesen; fehlgeschlagene Verarbeitung gezielt fortsetzen.
- Kein nachträgliches Umschreiben des Interessenprofils aufgrund von Feed-Inhalten.
- Keine erneute Agentenbewertung aller Artikel nach Abschluss der lokalen Pipeline.
- Lokale Ergebnisdatei beziehungsweise kurze Zusammenfassung zurückgeben; Versandkanal nur aus der bestehenden Konfiguration verwenden.
- Keine parallelen automatischen Wiederholungen starten, solange eine Instanz läuft.

Die App braucht dafür kein natives Hermes-Plugin und keinen MCP-Server. Falls später typisierte Werkzeuge für mehrere Clients nötig sind, können `run`, `status` und `results` über MCP angeboten werden; sie verwenden weiterhin denselben Kern.

### 12.3 Cron-Wrapper

Das geplante `newscrawler_job.py` verwendet nur Python-Standardbibliothek und startet die installierte App mit einer Argumentliste über `subprocess`, ohne Shell. App- und Konfigurationspfad kommen aus der Installation, nicht aus dem aktuellen Arbeitsverzeichnis.

Verhalten des Wrappers:

1. `run --once --json` aufrufen; die App erhält eine eigene Gesamtdeadline. Wrapper- und Hermes-Timeout liegen mit ausreichender Stop-Frist darüber: `Inferenzzeitlimit < App-Gesamtdeadline < Wrapper-Timeout < Hermes-Skripttimeout`.
2. JSON-Antwort und Exit-Code validieren.
3. Bei erfolgreichem Lauf ohne neuen Digest stdout leer lassen.
4. Bei neuer Ausgabe einen kurzen Bericht mit Ergebnisort ausgeben; optional den fertigen Markdown-Digest, falls dies die gewünschte Hermes-Zustellung ist.
5. Exit-Code 20 als erwartetes Überspringen behandeln und ohne Fehlalarm beenden.
6. Bei Teilfehlern oder Ausfällen einen kurzen Hinweis mit Lauf-ID ausgeben und einen Nicht-Null-Exit liefern.
7. Keine Secrets aus der Umgebung oder Fehlermeldungen ungefiltert an einen Messenger durchreichen.

Bei einem Wrapper-Timeout den eigenen Kindprozess kontrolliert beenden und nötigenfalls erzwingen; keine verwaiste NewsCrawler-Instanz hinterlassen. Die extern verwaltete Strata-Instanz bleibt dabei unberührt. Für jeden erneuten Start gelten wieder das gemeinsame Lock und die persistierten Zustände.

Die Strata-Schlüsselquelle gehört zur App. Bei Übergabe über das Hermes-Profil ist nur die dedizierte Variable freizugeben; alternativ liest die App eine geschützte eigene Secret-Datei. Der Wrapper darf sich nicht auf Hermes-intern verwaltete OpenAI-Schlüssel verlassen.

### 12.4 Geplante Einrichtung

Nach Implementierung, Installation des Wrappers und Prüfung der tatsächlich installierten Hermes-Version ist folgender Zeitplan vorgesehen:

```bash
hermes cron create "0 9,12,18 * * *" \
  --timezone Europe/Madrid \
  --no-agent \
  --script newscrawler_job.py \
  --name newscrawler-local
```

Der Wrapper wird zuvor im Skriptverzeichnis des aktiven Hermes-Profils bereitgestellt. `--script` bezeichnet eine Datei. Vor Einrichtung die Unterstützung der gezeigten Optionen mit `hermes cron create --help` prüfen. Betrieb und Historie werden mit `hermes cron status`, `hermes cron list`, `hermes cron run <job-id>` und `hermes cron runs <job-id>` kontrolliert. [Hermes CLI-Referenz](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/reference/cli-commands.md)

Für den regulären lokalen Zeitplan muss Hermes selbst zuverlässig laufen; dessen Gateway-Scheduler bleibt Teil des Betriebs. Der `no-agent`-Modus vermeidet lediglich eine weitere Agenteninferenz. Die NewsCrawler-App ruft Strata weiterhin für ihre Fachaufgaben auf. Hermes dokumentiert auch einen extern angestoßenen Scheduler-Tick für Skriptjobs. [Hermes Scheduler-Betrieb](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/cron.md#how-it-works)

### 12.5 Windows, WSL und gemeinsame Modellnutzung

Hermes dokumentiert sowohl nativen Windows-Betrieb als auch WSL2. Für den ersten Windows-Abnahmepfad sollen Hermes und die App nativ unter demselben Benutzer laufen. Bei einer vorhandenen WSL-Installation ist die Erreichbarkeit des Windows-Strata-Servers gesondert zu prüfen; `127.0.0.1` kann eine andere Netzwerkumgebung bezeichnen. Die SQLite-Datei sollte nicht gleichzeitig von nativen Windows- und WSL-Prozessen benutzt werden. [Hermes Windows-/WSL-Leitfaden](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/windows-wsl-quickstart.md)

Für interaktive Hermes-Steuerung ausschließlich mit lokalen Modellen Hermes separat auf denselben Strata-Endpoint und einen passenden Schlüssel konfigurieren. Bei Agentenaufrufen kann Hermes während eines Toolaufrufs mit der Pipeline um Inferenzkapazität konkurrieren. Deshalb startet die App mit nur einer gleichzeitigen Inferenzanfrage und ausreichend Timeout; diese Kombination gehört in den Benchmark.

### 12.6 Wechsel zwischen den Betriebsarten

| Wechsel | Vorgehen |
| --- | --- |
| Service → Hermes | Service stoppen, Ende aktiver Arbeit prüfen, `mode=external` setzen, Hermes-Job aktivieren |
| Hermes → Service | Hermes-Job pausieren, laufenden Auftrag abschließen, `mode=service` setzen, Service starten |

Beide Modi verwenden denselben Datenbestand und die gleiche Pipeline. Eine Migration beim Wechsel ist nicht nötig. Das gemeinsame Lock verhindert Überlappungen; persistierte Bewertung und Newsletter-Mitgliedschaft verhindern wiederholte Ausgabe bereits verarbeiteter Inhalte. Gleichzeitige Zeitplanung bleibt trotzdem eine Fehlkonfiguration, die `doctor` anhand verfügbarer lokaler Informationen melden soll.

## 13. Newsletter, Zustellung und inhaltliche Sicherheit

### 13.1 Lokale Ausgabe als Standard

Jeder fertige Digest wird unter einer stabilen Newsletter-ID in HTML, Markdown und JSON abgelegt. Dateien werden aus dem persistierten Snapshot erstellt; ein erneuter Export ruft kein Modell auf. HTML eignet sich für Browser und E-Mail, Markdown für Hermes, JSON für weitere lokale Verarbeitung.

Abgelehnte Artikel nur bei aktivierter Diagnoseoption ausgeben. Technische Fehler separat anzeigen. Die Entscheidung, ob ein Digest nur mit Diagnosedaten erzeugt wird, muss explizit sein; sie darf nicht aus Seiteneffekten des Mailers entstehen.

### 13.2 Versandzuverlässigkeit

Newsletter und Zustellauftrag vor dem SMTP-Aufruf gemeinsam speichern. Für denselben Newsletter, Kanal und Empfänger darf nur ein Auftrag entstehen. Eine stabile `Message-ID` verwenden und Versuche protokollieren.

SMTP garantiert keine exakt einmalige Zustellung: Bricht der Prozess nach Annahme durch den Server, aber vor lokaler Bestätigung ab, ist die Lage unklar. Solche Aufträge auf `unknown` setzen und nicht blind automatisch erneut senden. Eine stabile `Message-ID` hilft bei der Nachverfolgung, garantiert aber keine serverseitige Deduplikation.

Bei eindeutig vor der Annahme fehlgeschlagenen Versuchen ist eine begrenzte Wiederholung möglich. Lokale Dateien und Bewertungen bleiben bei Versandfehlern erhalten. Die Wiederholung der Zustellung braucht weder erneuten Crawl noch neue Inferenz.

### 13.3 Eingangs- und Ausgabehygiene

- Eingangsgrößen, Zahl der Artikel und HTTP-Redirects begrenzen.
- Quellen-URLs als Konfiguration behandeln; Feed-Inhalte dürfen keine auszuführenden Befehle liefern.
- Original-HTML vor Anzeige bereinigen; Autoescaping allein macht eingefügtes HTML nicht sicher.
- Nur zulässige HTTP-/HTTPS-Artikel-Links ausgeben; relative Links gegen die Quelle auflösen.
- Trackingbilder und aktive Inhalte aus lokalen Newslettern entfernen.
- Zugangsdaten und komplettes Interessenprofil im normalen Log vermeiden.
- Modellantworten ausschließlich als validierte Daten interpretieren.

## 14. Migration des vorhandenen Bestands

### 14.1 Vorhandene SQLite-Datei

Die bestehende `news_articles.db` nicht in-place umdeuten. Eine neue Datenbank mit versioniertem Schema anlegen und einen expliziten Import vorsehen:

1. Quelldatei lesend öffnen und Schema validieren.
2. Dry-Run mit Datensatz-, Duplikat- und Problemzählung ausgeben.
3. `source`, `title`, `title_en`, `content`, `link`, `lang`, Datumswerte und vorhandenen `hash` übernehmen.
4. `relevant` ist im Altschema Text; bekannte Werte kontrolliert auf Boolean beziehungsweise unbekannt abbilden.
5. Fehlende oder mehrdeutige Zeitzonen als Migrationsunsicherheit erfassen; nicht stillschweigend korrekte UTC-Werte behaupten.
6. Legacy-Hash und Herkunft aufbewahren; Identitäten beim Import normalisieren und nicht auf eine Übersichts-URL zusammenziehen.
7. Import transaktional durchführen und anhand des Importfingerprints wiederholbar machen.
8. Datensatzmengen, Stichproben und Integrität prüfen.

Der Altbestand enthält keinen belastbaren Zustellnachweis. Importierte Artikel standardmäßig als historisch und für automatische neue Zustellung gesperrt markieren. Eine gezielte Neubewertung oder erneute Ausgabe ist ein expliziter Bedienvorgang.

### 14.2 Cosmos DB

Ein Cosmos-Export ist nur erforderlich, wenn der aktuelle Cloud-Bestand übernommen werden soll. Dafür einen separaten einmaligen JSONL-Export-/Importpfad vorsehen, der `ArticleDocument` abbildet. Zugangsdaten bleiben im Exportwerkzeug; die lokale Standardinstallation benötigt kein Cosmos-SDK. Auch hier darf aus `relevant=true` keine bestätigte frühere Zustellung abgeleitet werden.

### 14.3 Parallelbetrieb und Umstellung

Zur Abnahme die lokale Anwendung zunächst mit Ausgabe in Dateien und deaktiviertem SMTP betreiben. Cloud- und lokale Ergebnisse anhand derselben gespeicherten Artikelstichprobe vergleichen, ohne zusätzliche bezahlte Modellaufrufe vorauszusetzen. Nach erfolgreicher Abnahme die zuständige Zeitplanung und Zustellung bewusst umstellen. Den bisherigen Cloud-Dienst nicht allein aufgrund der Fertigstellung des Plans deaktivieren.

## 15. Implementierungsphasen und Aufwand

Die Schätzungen gelten für eine erfahrene entwickelnde Person mit Python-Kenntnissen und Zugriff auf die Zielsysteme. Ein Personentag entspricht etwa einem fokussierten Arbeitstag. Wartezeiten für Hardware, Signierung und ungeklärte Strata-Versionen sind nicht enthalten.

| Phase | Arbeitspakete | Ergebnis und Abnahmekriterium | Aufwand |
| --- | --- | --- | --- |
| P0: Inferenznachweis | Schlüsselquelle einrichten; authentifizierte Modellliste, JSON-Modi und Parameter prüfen; kleines mehrsprachiges Bewertungsset sammeln; Referenzhardware erfassen | Dokumentierter Strata-Vertrag und erste Qualitäts-/Laufzeitmessung; Freigabe der Inferenzstrategie | 2–3 PT |
| P1: Paket und Persistenz | Separates Paket, Konfigurationsschema, CLI-Grundgerüst, reine Datenmodelle, SQLite-Migrationen, Locks und Statusmodell | Konfiguration und Datenbank ohne Azure-, OpenAI- oder Gmail-Zugangsdaten initialisierbar | 3–4 PT |
| P2: Quellen und Normalisierung | HTTP-Transport, acht RSS-/Atom-Konfigurationen, Málaga-Parser, Permalinks, Zeitnormalisierung, Identität/Versionen | Alle Quellen mit Fixtures geprüft; wiederholter Import erzeugt keine Doppelartikel | 3–5 PT |
| P3: Bewertung und Kuratierung | Strata-Adapter, Batching, Antwortvalidierung, mehrsprachige Prompts, Profilversionen und Wiederaufnahme | Ein vollständiger lokaler Bewertungs-/Kuratierungslauf; Fehler bleiben wiederholbar | 4–6 PT |
| P4: Ergebnisse und Zustellung | HTML-/Markdown-/JSON-Renderer, persistierter Newsletter-Snapshot, Outbox, optional SMTP | Kein Verlust bei Versandfehler; erneuter Export ohne Inferenz; unklare SMTP-Lage sichtbar | 3–4 PT |
| P5: Service-Modus | Feste Tageszeiten, Zeitzone, Catch-up, Graceful Shutdown, Heartbeat, Cleanup und Backup | Rechnerneustart und Modellverzögerung ohne doppelte Newsletter verarbeitet | 3–5 PT |
| P6: Hermes-Integration | Skill, plattformneutraler Wrapper, Exit-Code-Abbildung, Cron-Anleitung, Timeout-/Secret-Konfiguration | Ein interaktiver Aufruf und ein realer Cronlauf mit vorhandener Hermes-Version erfolgreich | 2–3 PT |
| P7: Auslieferung und Migration | OS-Bundles und Service-Dateien, Altbestandimport, Wiederherstellung, plattformübergreifende Abnahme | Installieren, starten, stoppen, aktualisieren und zurückrollen auf Zielsystemen dokumentiert geprüft | 5–8 PT |

**Gesamt: 25–38 Personentage**, zuzüglich etwa 20 % Reserve: **30–46 Personentage**, grob sechs bis zehn Arbeitswochen. Der nutzbare lokale CLI-Kern entsteht mit P0–P4 nach etwa 15–22 PT. Eine optionale lokale Weboberfläche erfordert gesondert etwa 5–8 PT und ist in dieser Schätzung nicht enthalten.

Abhängigkeiten: P0 entscheidet über die konkrete Umsetzung in P3. P1 ist Grundlage von P2–P6. P4 benötigt die kuratierten Ergebnisse aus P3. P5 und P6 werden erst gegen den stabilen CLI-Vertrag abgeschlossen. Plattformtests beginnen bereits in P1; Packaging wird nicht erst am Ende erstmals ausprobiert.

### Konkrete erste Arbeitspakete

1. Einen Strata-Schlüssel ausschließlich für die App über eine geschützte Quelle verfügbar machen.
2. Unter der vorhandenen Instanz Chat-Completion und benötigte JSON-Verträge prüfen.
3. Die neun Quellen und das vorhandene Interessenprofil als versionierte lokale Konfiguration erfassen.
4. `local_app/pyproject.toml`, Einstiegspunkt, Konfigurationsvalidierung und SQLite-Schema anlegen.
5. Reines Artikelmodell und gemeinsame Pipeline implementieren; keine Netzwerkaufrufe beim Import oder Konstruktor.
6. Zunächst Heise und Málaga als repräsentative RSS-/HTML-Pfade integrieren, anschließend die restlichen Quellen.
7. Einen vollständigen Lauf mit Strata und ausschließlich lokaler Dateiausgabe abnehmen.
8. Erst anschließend Service, Hermes-Cron und SMTP auf demselben Kern vervollständigen.

## 16. Test- und Abnahmeplan

### 16.1 Automatisierte Tests

| Bereich | Wesentliche Prüfungen |
| --- | --- |
| Parser | Gespeicherte echte RSS-/Atom-/HTML-Antworten, fehlende Felder, relative Links, beschädigtes Feed-XML, mehrere Málaga-Artikel |
| Identität | Trackingparameter, gleiche GUID, veränderter Teaser, gleiche Story aus mehreren Quellen, gleiche Übersichts-URL |
| Repository | Echte temporäre SQLite-Datei, Migrationen, Unique-Constraints, Rollback, alter/neuer Schemastand |
| Inferenzvertrag | Gültiges JSON, falsche Typen, fehlende/doppelte/fremde IDs, abgeschnittene Antworten, Authfehler und Timeouts |
| Pipeline | Zweiter identischer Lauf, Strata-Ausfall nach Speicherung, Neustart zwischen Stufen, keine neuen Feedartikel bei offenen Bewertungen |
| Newsletter | Höchstens drei Artikel je Quelle, geschützte Inhalte, HTML-Escaping, reproduzierbarer Export aus Snapshot |
| Zustellung | Fehler vor SMTP-Annahme, unklare Annahme, doppelter Retry, deaktiviertes SMTP ohne Zugangsdaten |
| Scheduler | DST, Neustart, Schlaf-/Aufwachphase, verpasste Termine, identischer Slot, manuelle Ausführung während Servicebetrieb |
| Nebenläufigkeit | Zwei echte Prozesse mit demselben Datenverzeichnis; kein doppelter Auftrag und kein Doppelversand |
| Hermes | JSON auf stdout, Logs auf stderr, leere Ausgabe ohne Neuigkeiten, Exit-Code 20, Skript- und Prozess-Timeout |
| Migration/Backup | 93 Altartikel nachvollziehbar importieren, Wiederholungsimport, unbekannte Zustellhistorie, Restore und Integrität |

Live-Feedtests und echte Strata-Tests separat markieren. Standardtests dürfen weder Internet noch OpenAI-, Cosmos- oder Gmail-Zugänge benötigen. Parsertests prüfen Parser mit gespeicherten Antworten; Inferenzvertragstests dürfen gezielt künstliche ungültige Antworten verwenden. Qualität wird dagegen anhand realer Artikel geprüft.

Die bisherige Testkonfiguration wird bei Übernahme bereinigt, sodass relevante Tests nicht durch unterschiedliche Verzeichnisnamen fehlen. Ein simples `pytest -m 'not openai'` genügt beim aktuellen Projekt nicht als verlässlicher Offline-Testlauf.

### 16.2 Modellqualität

Ein initiales Referenzset von mindestens 100 realen Artikeln aus den vorhandenen Quellen manuell als relevant/irrelevant markieren. Deutsch, Englisch, Spanisch, Werbung, Grenzfälle und Story-Duplikate einschließen. Das bestehende Interessenprofil verwenden; keine automatisch erzeugten Labels als Referenz behandeln.

Als vorgeschlagene Freigabeschwellen gelten:

- Mindestens 90 % Präzision bei als relevant ausgewählten Artikeln und mindestens 85 % Recall im initialen Referenzset.
- Grenzfälle und Unterschiede zur bisherigen Auswahl manuell beurteilen; die Werte sind Ziele, keine gemessene Leistung.
- Nach höchstens einer kontrollierten Formatkorrektur erfüllen alle im Test erfolgreich abgeschlossenen Batches den Vertrag. Verbleibende Fehler müssen als Fehler sichtbar bleiben.
- Der Refiner erzeugt keine unbekannten IDs und die deterministische Quellenbegrenzung wird immer eingehalten.
- Wiederholte warme Referenzläufe einschließlich gleichzeitiger Hermes-Nutzung abschließen; p95-Laufzeit unter dem konfigurierten Gesamtbudget halten.
- Hardware, Strata-Version, Modellkennung, Quantisierung und Promptversion gemeinsam mit den Messergebnissen protokollieren.

Falls die Schwellen nicht erreicht werden, zuerst Prompt, Teaserlänge und Batchgröße optimieren. Ein anderes lokal verfügbares Modell oder eine andere Quantisierung ist eine explizite weitere Entscheidung; kein automatischer Wechsel zu einem Cloudanbieter.

### 16.3 Plattformmatrix

| Kombination | Umfang |
| --- | --- |
| Windows x64, native App | CLI, Hermes, WinSW-Service, Pfade mit Leerzeichen, Neustart und Rechte |
| Linux x86_64 | CLI, Hermes, systemd, Betrieb ohne aktive Desktopanmeldung |
| macOS arm64 | CLI, Hermes, launchd, vorhandene Strata-/Metal-Laufzeit, Sleep/Wake |
| Windows + WSL2 | Zusätzlicher Integrationspfad; Netzwerk und Pfadgrenzen separat prüfen |
| Intel-Mac / weitere Architekturen | App-Portabilität gesondert möglich; Strata-Unterstützung nicht voraussetzen |

Insbesondere trennt die Abnahme **App-Portabilität** von **lokaler Modellverfügbarkeit**. Strata dokumentiert für den Mac Apple Silicon; Intel-Macs werden dort nicht als unterstützte Modellplattform geführt. Ein plattformneutrales Python-Paket allein garantiert daher noch keinen lokal inferierenden Komplettbetrieb auf jeder Hardware. [Strata auf dem Mac](https://github.com/Niko1221/Strata/blob/main/docs/MAC.md)

## 17. Packaging, Betrieb und Rückfall auf eine ältere Version

- Separate CI-Jobs für Windows, Linux und macOS; Tests und Bundles auf dem jeweiligen Zielsystem bauen.
- Zunächst ein Wheel für Entwicklung und ein PyInstaller-Verzeichnisbundle für Nutzung ohne Python-Installation erzeugen.
- Parser, Templates und Konfigurationsvorlagen als Paketressourcen einschließen. Dynamische Pluginimports für eingefrorene Bundles durch eine explizite Registry ersetzen.
- Strata, Hermes und Modellgewichte als getrennte Voraussetzungen führen; keine versteckten großen Modelldownloads im App-Installer.
- Unter Linux eine definierte Mindestdistribution zum Bauen verwenden; glibc-Kompatibilität prüfen. macOS arm64 separat bauen; weitere Architekturen erst nach Abnahme ausliefern.
- Paketprüfsummen, Versionsanzeige und verständliche Installationsanleitung liefern. Signierung für reguläre Desktopauslieferung nach Bedarf einrichten.
- Service beim Upgrade kontrolliert stoppen, Backup anlegen, Schema migrieren und neuen Stand prüfen.
- Rückkehr zu einer älteren Version nur mit kompatiblem Schema oder Wiederherstellung des Backups; keine automatische ungetestete Down-Migration.
- Deinstallation entfernt Programm und Service-Registrierung; Nutzdaten nur auf ausdrücklichen Löschbefehl entfernen.

PyInstaller erzeugt betriebssystemspezifische Bundles und ist kein universeller Cross-Compiler. Deshalb muss die Build-Matrix reale Zielsysteme abdecken. [PyInstaller-Betriebsmodell](https://pyinstaller.org/en/stable/operating-mode.html)

## 18. Risiken und noch zu treffende Entscheidungen

| Risiko / offene Entscheidung | Stand | Geplante Behandlung |
| --- | --- | --- |
| Strata-Authentifizierung | API verlangt Schlüssel; Quelle noch nicht für die neue App eingerichtet | P0: dedizierte Secret-Referenz festlegen |
| JSON-/Schema-Kompatibilität | Noch keine authentifizierte Completion getestet | P0: Formatmodus nachweisen und fest konfigurieren |
| Lokale Modellqualität | Health bestätigt Modell, keine fachliche Eignung | Referenzset und Freigabeschwellen in P0/P3 |
| Hermes-Version und Installation | NousResearch als Planungsannahme; lokal nicht geprüft | P6: Version, Profil und Cronoptionen bestätigen |
| Beide Clients verwenden Strata | Mögliche Konkurrenz um Speicher und Anfragen | Eine Pipeline-Inferenz gleichzeitig; gemeinsamer Lasttest |
| Service vor Benutzerlogin | NewsCrawler allein genügt nicht, wenn Strata nur im Benutzerdesktop läuft | Startkonzept für beide Prozesse je Zielsystem abnehmen |
| Newsletter-SMTP | Optional; lokaler Export reicht für Kernfunktion | SMTP standardmäßig aus; gewünschte Zustellung bei Einrichtung wählen |
| Historischer Bestand | SQLite lokal vorhanden; Cosmos-Bestand nicht exportiert | Importumfang separat entscheiden, Historie ohne Zustellnachweis sperren |
| Veränderliche Quellen | HTML-Strukturen und Feeds können ausfallen | Fixtures, Quellenstatus und sichtbare Teilfehler |
| Unklare Mailannahme | Exakt-einmalige Zustellung über SMTP nicht garantiert | `unknown`-Zustand und gezielte Klärung statt blindem Retry |
| Hardwareübergreifende Portabilität | App und Strata haben unterschiedliche Anforderungen | Pro Plattform/Architektur konkrete Freigabe führen |

Diese Punkte blockieren die Dokumentation und Grundarchitektur nicht. P0 klärt die wenigen integrationskritischen Annahmen vor größerem Implementierungsaufwand.

## 19. Definition of Done

Die lokale Anwendung ist vollständig umgesetzt, wenn:

1. Alle neun bestehenden Quellen mit dem vorhandenen Interessenprofil eingebunden sind.
2. Ein vollständiger Lauf ohne Azure-, OpenAI-Cloud- oder Google-Translate-Aufruf funktioniert.
3. Bewertung und Kuratierung nachweislich das lokale Strata-Modell auf Port 8080 verwenden.
4. Die App ohne SMTP-Zugangsdaten lokale Ergebnisse erzeugt.
5. Service und einmaliger CLI-Aufruf denselben Verarbeitungskern verwenden.
6. Hermes die App interaktiv aufrufen und über einen geprüften Cron-Wrapper steuern kann.
7. Nur ein Scheduler aktiv ist und parallele Startversuche keine doppelten Zustellaufträge erzeugen.
8. Modell-, Quellen- und Versandfehler fortsetzbar und von Ablehnung getrennt sind.
9. Newsletter-Mitgliedschaft und Zustellung unabhängig vom Artikelbestand nachvollziehbar sind.
10. Die Modellqualitätsziele auf dem vereinbarten Referenzset erreicht oder bewusst angepasste Ziele dokumentiert sind.
11. Backup, Wiederherstellung, Altbestandimport und Versionswechsel geprüft sind.
12. CLI, Service-Installation und Hermes-Integration auf Windows, macOS und Linux die definierte Plattformabnahme bestehen.

Die empfohlene Reihenfolge ist damit klar: **zuerst den realen Strata-Vertrag prüfen, danach einen vollständigen lokalen CLI-Durchlauf bauen und anschließend Service sowie Hermes auf denselben Kern setzen.**
