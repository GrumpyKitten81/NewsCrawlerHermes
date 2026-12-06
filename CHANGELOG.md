# Changelog

## Unreleased

- OpenRouter als explizites Cloud-Opt-in mit dedizierter Schlüsselquelle, strengem
  HTTPS-Endpunkt, sichtbaren Guthaben-/API-Fehlern und Provider-Cacheidentität.
  Gemeinsamer Verarbeitungskern bleibt erhalten; kein automatischer Cloud-Fallback.
- Reproduzierbarer opt-in OpenRouter-Smoke-Test mit ausschließlich synthetischen
  Daten, temporärer Datenbank und maximal 256 Ausgabetokens pro Anfrage.

- Hermes-Preflight schreibt JSON unabhängig von der Windows-Codepage in UTF-8
  und erkennt den nativen CLI-Pfad unter Windows (`Scripts/*.exe`).

- Windows-Exporte verwenden LF-Zeilenenden wie auf Linux/macOS; der synthetische
  Beispiel-Newsletter ist damit plattformübergreifend bytegenau reproduzierbar.
- Backend-Fehler bei HTTP 400/422 geben keine rohen Antworttexte mehr aus;
  die begrenzte Analyse für Konfigurationshinweise bleibt erhalten.
- Quelldistribution enthält auch die dokumentierten Beispiele und `README.de.md`.

- Lokale Inferenz-Backends über Strata hinaus: optionale Authentifizierung
  (`require_api_key = false` für Ollama/LM Studio), backend-neutrale
  Health-Prüfung (`/health`, sonst `/v1/models`), handlungsweisende Fehler bei
  abgelehnten `response_format`-/`reasoning_effort`-Parametern und Annahme
  schema-gültiger `reasoning_content`-Antworten. RUNBOOK-Abschnitt
  „Modell-Backends“ mit Smoke-Test-Anleitung; LM Studio und Ollama live validiert
  (Ollama mit `max_batch_articles = 5` für 3B-Kleinmodelle; siehe VALIDATION).
- Englischsprachiges README (`README.md`, deutsch erhalten in `README.de.md`)
  und agent-erster Quickstart `docs/QUICKSTART.md` inkl. kopierbarem
  Hermes-Prompt, Beispielbericht und manuellem Entwickler-Fallback.
- Zero-Manual-Onboarding über Hermes: Agenten-Ablauf `docs/ONBOARDING.md`,
  lesbarer Preflight `scripts/hermes_onboarding_check.py` (`--json`),
  `render_hermes.py --name` für benannte, nicht überschreibende Wrapper.
- Beispiel-Newsletter aus synthetischen Artikeln (`examples/sample_digest/`,
  reproduzierbar über `scripts/generate_sample_digest.py`) und opt-in-Beispielfeeds
  (`examples/sources.optin.toml`); Standardkonfiguration bleibt quellenleer.

- README auf Motivation, Newsletter und erweiterbare Quellen ausgerichtet; technische Anleitungen im Runbook gebündelt.
- Anbieter-Defaults und anbieterspezifische Regeln entfernt; Quellen sind standardmäßig leer.
- Generische HTML-Extraktion per CSS und ausdrücklich konfigurierte private Python-Parser.
- Neutrale Quellenvorlagen, ignorierte lokale Pluginordner und Parserfingerprints für Cache-Invalidierung.
- Individuelle Quellenentfernung entfernt keine Unterstützung für den jeweiligen Quellentyp.
- Bestehende explizite Quellenlisten und lokale Daten bleiben erhalten; keine Datenbankmigration nötig.
- Digest-Branding in HTML, Markdown und SMTP-Betreff klar als NewsCrawler Hermes
  (lokal) gekennzeichnet, getrennt von der Azure-Version.
- MIT-Lizenz, Paket-Lizenzmetadaten und GitHub-Issue-Meldeweg ergänzt.
- Echte Feed-Fixtures im aktuellen Stand durch synthetische Daten ersetzt; Historie bleibt erhalten.
- SQLite-Verbindungen bei Backup/Import und in Tests explizit geschlossen.
- Benutzerpfade und Diensttests über Betriebssysteme hinweg konsistent behandelt.
- CodeQL für öffentliche Repositories vorbereitet und Kompatibilität mit der von Dependabot verwendeten uv-Version hergestellt.

## 0.2.0 – 2026-12-05

- Lokale Verarbeitung der neun bisherigen Quellen mit individuell konfigurierbarem Profil.
- Neutrale ausgelieferte Profilvorlage; persönliches Bestandsprofil ausschließlich lokal.
- SQLite-Identitäten, Inhaltsversionen, Profile-/Modellcache und wiederaufnehmbare Läufe.
- Authentifizierter Strata-Client mit Budgetierung und strengen JSON-/ID-Verträgen.
- Persistente, sichere HTML-/Markdown-/JSON-Newsletter und optionale TLS-SMTP-Outbox.
- CLI für Initialisierung, Diagnose, Verarbeitung, Wiederaufnahme, Status und Exporte.
- Scheduler mit UTC-Slots, DST-Regeln, Catch-up und kontrolliertem Worker-Lebenszyklus.
- Historischer SQLite-/Cosmos-JSONL-Import, Aufbewahrung sowie Backup/Restore.
- Hermes-Skill/-Wrapper, Dienstgeneratoren und PyInstaller-Bundle samt Ressourcen.
- Integrationstests für Wiederaufnahme, echte Prozesslocks, SMTP-Zustände und Wartung;
  reale Feed-Fixtures und dokumentierte Live-Prüfungen.

## 0.1.0 – 2026-12-05

- Initiales Python-Grundgerüst, Konfigurationsprüfung, CI und Projektdokumentation.
- Originalkonzept unverändert unter `docs/concept/` eingeordnet.
