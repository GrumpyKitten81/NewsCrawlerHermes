# Custom Sources and Private Parsers

The public package knows source types, not specific providers. Each new
configuration has `sources = []`. The local `config.toml` is neither included in the package
nor tracked by Git. Existing explicit sources continue to work;
`init` does not override them. Retain source IDs for existing datasets.

## Templates and First Source

`init` copies three disabled TOML examples and one parser example to
`source_templates/` next to the configuration. Copy the desired block into the
private `config.toml`. **When adding the first block, remove the existing line `sources = []`**, since TOML does not allow defining the same key twice.
The `.test` addresses are intentional placeholders; enter your own URL and only then
set `enabled = true`. Changes do not require intervention in the core.

```toml
[[sources]]
id = "my_source"
name = "My feed"
url = "https://example.test/feed.xml"
kind = "rss"
lang = "de"
enabled = false
rules = ""
```

RSS and Atom use the same parser. Source rules supplement the global
interest profile. Remove a block or set `enabled=false` to disable this source.
The other parser types and the stored history remain intact.
Without active sources, `run` and `serve` return exit code 2, `sources list` returns an empty
list, and `doctor` returns a source warning.

## Static HTML pages

An HTML block uses `kind="html"` and immediately below it, for example:

```toml
[sources.html]
item_selector = "article"
title_selector = "h2"
link_selector = "h2 a[href]"
content_selector = ".summary"
date_selector = "time[datetime]"
date_attribute = "datetime"
```

`item_selector`, `title_selector` and `link_selector` are required. Title,
link, optional teaser and date are searched within each article block.
With `:scope` the article block itself is selected, for example when `item_selector` already
selects a `<a>` element. Links come from `href`; the optional date attribute
defaults to `datetime`.
Relative links refer to the actual response address after redirects.
Uninterpretable or timezone-less date values remain unknown.

Invalid individual articles are skipped; article blocks are limited per response.
If no valid article is found, a source error appears.
Unsafe links and the common overview address are not adopted as permalinks.
Selectors must be valid CSS. JavaScript rendering, browser control,
automatic follow-up pages and detail page/full text retrieval do not belong to this parser.

## Private Python parsers

Copy the example file `source_templates/custom_site.py.example` to
`source_plugins/custom_site.py` and adjust it there. The folder is located next to
the configuration; another explicit location is possible via `[plugins].directory`.
Record private folders within a checkout in `.gitignore` yourself
if they deviate from the standard name; never place them under `src/` or package resources.

```toml
[[sources]]
id = "custom_source"
name = "My custom source"
url = "https://example.test/custom-news/"
kind = "plugin"
plugin = "custom_site"
lang = "de"
enabled = false
rules = ""
[sources.options]
category = "technology"
```

The plugin name is a simple file stem without `.py`, directories or dots.
The file must be located within the configured plugin folder; symlinks may not
leave this folder. The maximum file size is 1 MB.

The interface is:

```python
def parse(content: bytes, source: SourceConfig, limit: int) -> list[Article]: ...
```

The core fetches the URL and passes the limited response bytes. `source.options`
contains the optional private parameters. Parsers should work without I/O during import and
parsing. They provide at most `limit` real `Article` objects with the
configured source ID, title and an article permalink. The core validates and
normalizes return values; technical errors are not stored as rejections.

Plugins are **trusted local Python code with the rights of the process**,
not a sandbox. Feed texts and model responses cannot select or
install plugins. Only explicitly configured, enabled and selected plugins
are executed. `doctor` reads the files for checking but does not execute them.
Import/parser errors appear as source errors without private error text;
other sources continue running. Missing selected files are configuration errors.

Wheel and native bundles support external parsers using the Python standard library
and already bundled libraries, for example BeautifulSoup. Additional
dependencies and relative imports of further private modules are not provided for in this first
interface. Parser files are not copied into the application build; neutral templates,
on the other hand, are included.

## Parser changes and operation

Source configuration and plugin file content determine the parser fingerprint.
Changes to selectors, options, or code invalidate HTTP validators and the
evaluation cache; already published articles remain protected against re-publication.
The evaluation fingerprint applies to the active source profile: changes can also
allow other not-yet-published articles to be re-evaluated.

All write operations remain under the same process lock, and CLI, service, and
Hermes use the same core. After an upgrade, changed parser fingerprints can lead
to re-evaluation of content that has not been published yet. Local URLs,
plugin files, profiles, and data are not automatically migrated or overwritten.
The historical concept and Git history are not cleaned up by this restructuring.
