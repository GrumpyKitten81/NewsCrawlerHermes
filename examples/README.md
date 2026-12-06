# Beispiele (opt-in)

Nichts hier ist vorkonfiguriert oder wird automatisch aktiv.

- `sources.optin.toml` — vollständige Konfiguration mit drei bekannten,
  öffentlichen RSS-/Atom-Beispielfeed fremder Anbieter (nur als Einstieg und
  Link; Anbieterrechte vor Dauerbetrieb prüfen). Übernehmen = selbst entscheiden.
- `sample_digest/` — Beispiel-Newsletter aus ausdrücklich synthetischen,
  erfundenen Artikeln (Links auf `example.org`) als HTML, Markdown und JSON.
  Reproduzierbar mit `uv run --locked python scripts/generate_sample_digest.py`;
  ein Test hält die kommitierten Dateien byte-genau synchron.

Anleitung und Abgrenzung: [docs/SAMPLE.md](../docs/SAMPLE.md).
