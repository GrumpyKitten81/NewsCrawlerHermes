"""Write portable SHA-256 checksums for release archives."""

import argparse
import hashlib
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    paths = sorted(p for p in args.directory.iterdir() if p.is_file() and p.name != "SHA256SUMS")
    lines = [hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name for p in paths]
    (args.directory / "SHA256SUMS").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
