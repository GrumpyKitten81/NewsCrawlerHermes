# Beispiel-Newsletter und opt-in-Quellen

Dieses Dokument trennt drei Dinge: den **Beispiel-Newsletter** (ohne Netz und
Modell reproduzierbar), die **opt-in-Beispielquellen** (erst nach ausdrücklicher
Übernahme aktiv) und die **Standardkonfiguration**, die immer quellenleer bleibt.

## Beispiel-Newsletter ansehen

Ohne Installation von Quellen oder Inferenz:

- Fertige Ausgabe im Checkout: `examples/sample_digest/newsletter-<id>/digest.html`,
  `digest.md`, `digest.json`. Alle Artikel sind frei erfunden und verlinken auf
  `example.org`; Quellenamen tragen ausdrücklich „Synthetische Beispielquelle“.
- Nachbau, byte-genau reproduzierbar:

  ```sh
  uv run --locked python scripts/generate_sample_digest.py
  ```

  Der Newsletter besteht aus den synthetischen Fixtures
  `examples/sample_digest/articles.sample.json` und demselben Renderer, der auch
  echte Digests erzeugt (HTML/Markdown/JSON, Originaltitel und Quellenlinks
  erhalten). Exporte verwenden auf allen Betriebssystemen UTF-8 und LF-Zeilenenden,
  damit auch unter Windows dieselben Bytes entstehen. Das Format `json` zeigt
  den vollständigen Snapshot-Vertrag.
- `tests/unit/test_sample_digest.py` prüft, dass die kommitierten Dateien zum
  Fixture passen und keine echten Anbieterinhalte enthalten sind. Nach jeder
  Änderung an Fixture oder Renderer die Generierung erneut ausführen und das
  Ergebnis mitcommiten.

Der Beispiel-Demonstriert auch Sonderfälle des Formats: einen Artikel ohne
Permalink (`identity_kind = "fallback"`, gekennzeichnet als Quellenlink) und eine
Diagnose-Zeile für verworfene Artikel.

## Opt-in-Beispielquellen aktivieren

`examples/sources.optin.toml` ist eine vollständige Konfiguration mit drei
bekannten öffentlichen Feeds (tagesschau.de, BBC Technology, Python Insider als
Atom-Beispiel; Atom liest derselbe Parser, `kind = "rss"`). Sie wird **niemals
automatisch** verwendet:

1. Als eigene lokale `config.toml` übernehmen (oder die `[[sources]]`-Blöcke in
   die bestehende Konfiguration kopieren; dabei die Zeile `sources = []` löschen).
2. Anbieterrechte prüfen: Die Datei verlinkt nur die Feeds; Abruf, Bewertung und
   Speicherung der Artikeln fremder Anbieter geschehen in deiner lokalen
   Instanz und unterliegen den Nutzungsbedingungen der Anbieter.
3. `newscrawler-local doctor` und dann einen ersten `run` ausführen.

Die Auslieferung eines Beispiel-Newsletters aus echten Feeds hängt an deiner
lokalen Inferenz und wird bewusst nicht mitkommitiert: Nachrichtenartikel fremder
Anbieter gehören nicht in das Repository. Für die Hermes-Onboarding-Validierung
kann der synthetische Beispiel-Newsletter als Referenzausgabe dienen
(siehe [Hermes-Integration](../integrations/hermes/README.md)).

## Reichweite und Grenzen

- Der Beispiel-Newsletter läuft offline; SMTP bleibt in allen Beispielkonfigurationen
  deaktiviert, es erfolgt keine externe Zustellung.
- Kein Anspruch auf Aktualität der drei Beispiel-Feeds: Umbenennung oder
  Abschaltung einzelner Anbieter ist möglich; `doctor` meldet dann einen
  Quellenfehler, die anderen Quellen laufen weiter.
