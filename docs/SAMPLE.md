# Example newsletter and opt-in sources

This document separates three things: the **example newsletter** (reproducible without network and
model), the **opt-in example sources** (active only after explicit
adoption), and the **standard configuration**, which always remains source-empty.

## View example newsletter

Without installation of sources or inference:

- Finished output in the checkout: `examples/sample_digest/newsletter-<id>/digest.html`,
  `digest.md`, `digest.json`. All articles are freely invented and link to
  `example.org`; source names explicitly carry "Synthetic example source".
- Reproduction, byte-exact reproducible:

  ```sh
  uv run --locked python scripts/generate_sample_digest.py
  ```

  The newsletter consists of the synthetic fixtures
  `examples/sample_digest/articles.sample.json` and the same renderer that also
  generates real digests (HTML/Markdown/JSON, original titles and source links
  preserved). Exports use UTF-8 and LF line endings on all operating systems,
  so that the same bytes are produced even under Windows. The format `json` shows
  the complete snapshot contract.
- `tests/unit/test_sample_digest.py` checks that the committed files match
  the fixture and do not contain any real provider content. After every
  change to the fixture or renderer, run the generation again and commit the
  result.

The example also demonstrates special cases of the format: an article without
permalink (`identity_kind = "fallback"`, marked as source link) and a
diagnostic line for discarded articles.

## Enable opt-in example sources

`examples/sources.optin.toml` is a complete configuration with three
known public feeds (BBC World, BBC Technology, Python Insider as
Atom example; Atom reads the same parser, `kind = "rss"`). It is **never used automatically**:

1. Adopt as your own local `config.toml` (or copy the `[[sources]]` blocks into
   the existing configuration; delete the line `sources = []` in the process).
2. Check provider rights: The file only links to the feeds; retrieval, evaluation, and
   storage of articles from foreign providers happen in your local
   instance and are subject to the terms of use of the providers.
3. Run `newscrawler-local doctor` and then a first `run`.

The delivery of an example newsletter from real feeds depends on your
local inference and is deliberately not committed: news articles from foreign
providers do not belong in the repository. For Hermes onboarding validation,
the synthetic example newsletter can serve as reference output
(see [Hermes integration](../integrations/hermes/README.md)).

## Scope and limitations

- The example newsletter runs offline; SMTP remains disabled in all example configurations,
  no external delivery takes place.
- No claim to timeliness of the three example feeds: renaming or
  shutdown of individual providers is possible; `doctor` then reports a
  source error, the other sources continue running.
