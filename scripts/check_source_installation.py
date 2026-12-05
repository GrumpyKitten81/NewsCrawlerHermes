"""Black-box source smoke test using only a temporary loopback HTTP fixture server."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class FixtureServer(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def reply(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self.reply(b'<article><h2><a href="/one">External parser</a></h2></article>')

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        payload = json.loads(body["messages"][1]["content"])
        ids = [row["article_id"] for row in payload["untrusted_articles"]]
        if "evaluations" in body["messages"][0]["content"]:
            value = {"evaluations": [{"article_id": i, "relevant": True} for i in ids]}
        else:
            value = {"kept_article_ids": ids}
        response = {
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}]
        }
        self.reply(json.dumps(response).encode())


def check_sources(cli: Path, work: Path) -> None:
    """Use the installed executable, never import checkout code in the tested process."""
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("NEWSCRAWLER_")
    }
    environment["NEWSCRAWLER_STRATA_API_KEY"] = "packaging-test-key"
    config = work / "config.toml"
    base_args = [str(cli), "--config", str(config)]

    def invoke(*args: str) -> dict:
        result = subprocess.run(
            [*base_args, *args],
            cwd=work,
            env=environment,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
        return json.loads(result.stdout)

    empty = invoke("sources", "list", "--json")
    assert empty["sources"] == []
    assert (work / "source_templates" / "html.example.toml").is_file()
    plugin_dir = work / "source_plugins"
    plugin_dir.mkdir(exist_ok=True)
    # Copy the shipped neutral template into the operator-owned external directory.
    (plugin_dir / "custom.py").write_bytes(
        (work / "source_templates" / "custom_site.py.example").read_bytes()
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureServer)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for kind in ("plugin", "html"):
            # Separate temporary data sets ensure both parsers perform a full run.
            text = (
                "config_version=1\n"
                '[profile]\nfile="profile.txt"\n'
                '[storage]\ndata_dir="data-' + kind + '"\n'
                '[inference]\nbase_url="http://127.0.0.1:'
                + str(server.server_port)
                + '/v1"\nmodel="smoke"\nmax_retries=0\n'
                '[[sources]]\nid="demo"\nname="Synthetic fixture"\n'
                'url="http://127.0.0.1:'
                + str(server.server_port)
                + '/fixture"\nkind="'
                + kind
                + '"\n'
            )
            if kind == "plugin":
                text += 'plugin="custom"\n'
            else:
                text += (
                    '[sources.html]\nitem_selector="article"\n'
                    'title_selector="h2"\nlink_selector="a"\n'
                )
            config.write_text(text, encoding="utf-8")
            invoke("init", "--json")
            result = invoke("run", "--once", "--delivery", "none", "--json")
            assert result["counts"]["selected"] == 1
            snapshot = json.loads(Path(result["newsletter"]["files"]["json"]).read_text())
            assert snapshot["items"][0]["title"] == "External parser"
            assert invoke("run", "--once", "--delivery", "none", "--json")["newsletter"] is None
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
    print(
        "External private plugin and generic HTML pipeline verified "
        "without internet or real inference."
    )
