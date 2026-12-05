"""Generate platform service files without installing or starting a service."""

from __future__ import annotations

import argparse
import plistlib
import xml.etree.ElementTree as ET
from pathlib import Path


def systemd_quote(value: str) -> str:
    if any(c in value for c in "\n\r\0"):
        raise ValueError("Invalid service argument")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


def generate(platform: str, app: Path, config: Path, logs: Path) -> tuple[str, bytes]:
    command = [str(app), "--config", str(config), "serve"]
    if platform == "linux":
        content = "\n".join(
            [
                "[Unit]",
                "Description=Local NewsCrawler (Strata)",
                "After=network-online.target",
                "Wants=network-online.target",
                "",
                "[Service]",
                "Type=simple",
                "ExecStart=" + " ".join(systemd_quote(s) for s in command),
                "Restart=on-failure",
                "RestartSec=30",
                "TimeoutStopSec=30",
                "UMask=0077",
                "NoNewPrivileges=true",
                "PrivateTmp=true",
                "",
                "[Install]",
                "WantedBy=default.target",
                "",
            ]
        )
        return "newscrawler-local.service", content.encode()
    if platform == "macos":
        value = {
            "Label": "com.local.newscrawler",
            "ProgramArguments": command,
            "RunAtLoad": True,
            "KeepAlive": {"SuccessfulExit": False},
            "ThrottleInterval": 30,
            "ExitTimeOut": 30,
            "StandardOutPath": str(logs / "service.stdout.log"),
            "StandardErrorPath": str(logs / "service.stderr.log"),
        }
        return "com.local.newscrawler.plist", plistlib.dumps(value)
    root = ET.Element("service")
    for tag, text in [
        ("id", "NewsCrawlerLocal"),
        ("name", "Local NewsCrawler"),
        ("description", "Local Strata news curation"),
        ("executable", str(app)),
        ("arguments", '--config "' + str(config) + '" serve'),
        ("logpath", str(logs)),
        ("startmode", "Automatic"),
        ("stoptimeout", "30 sec"),
    ]:
        ET.SubElement(root, tag).text = text
    ET.SubElement(root, "onfailure", {"action": "restart", "delay": "30 sec"})
    return "newscrawler-local.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=["linux", "macos", "windows"], required=True)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not all(p.is_absolute() for p in (args.app, args.config, args.logs, args.output)):
        parser.error("All paths must be absolute")
    args.output.mkdir(parents=True, exist_ok=True)
    name, data = generate(args.platform, args.app, args.config, args.logs)
    target = args.output / name
    with target.open("xb") as handle:
        handle.write(data)
    print(target)


if __name__ == "__main__":
    main()
