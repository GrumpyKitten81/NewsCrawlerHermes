# Distribution

`uv build` builds the wheel and source distribution. `scripts/check_wheel.py` installs
the wheel along with locked runtime dependencies in a fresh environment and
tests the CLI and resources outside the checkout directory.
The wheel and bundle checks also execute the HTML pipeline and an external
private plugin against a temporary loopback test server. Messages and
inference responses are synthetic; internet access and real Strata inference are
not used during this process.

```sh
uv run --locked --group packaging pyinstaller packaging/newscrawler.spec
```

The result is located at `dist/newscrawler-local/`, the binary file is named
`newscrawler-local` or `newscrawler-local.exe`. The bundle contains
configuration/profile templates, SQL migration, templates, timezone data, and
package metadata. Strata, Hermes, and model weights remain separate.
Specific sources and private parsers are not included. `init` exports
deactivated source examples; private parsers remain alongside the local
configuration in `source_plugins/`. See [Sources and Plugins](../docs/SOURCES.md).
Bundles must be built and tested on the respective target system.

```sh
uv run --locked python scripts/check_bundle.py
```

Generate service files without activation:

```sh
uv run --locked python scripts/render_service.py --platform linux --app /absolute/path/newscrawler-local --config /absolute/path/config.toml --logs /absolute/log-path --output /absolute/new/template-path
```

Use `--platform macos` for macOS, `--platform windows` for Windows.
The paths must belong to the respective target system. Create a log directory with appropriate
permissions before starting, set `mode="service"`, and stop other schedulers.
See [Linux](linux/README.md), [macOS](macos/README.md), [Windows](windows/README.md)
and the [Runbook](../docs/RUNBOOK.md).
