# Examples (opt-in)

Nothing here is preconfigured or automatically activated.

- `sources.optin.toml` — complete configuration with three known,
  public RSS/Atom example feeds from third-party providers (only as an entry point and
  link; check provider rights before continuous operation). Adoption = decide for yourself.
- `sample_digest/` — sample newsletter from explicitly synthetic,
  invented articles (links to `example.org`) as HTML, Markdown, and JSON.
  Reproducible with `uv run --locked python scripts/generate_sample_digest.py`;
  a test keeps the committed files byte-exact in sync.

Instructions and distinction: [docs/SAMPLE.md](../docs/SAMPLE.md).
