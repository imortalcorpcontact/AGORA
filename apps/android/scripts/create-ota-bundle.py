#!/usr/bin/env python3
"""Create a root-level Capacitor OTA bundle and print its SHA-256 checksum."""
from __future__ import annotations

import argparse
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WEB_DIST = ROOT / "web" / "dist"
OUTPUT_DIR = ROOT / "apps" / "android" / "ota"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="New semantic version, e.g. 1.0.1")
    args = parser.parse_args()
    if not re.fullmatch(r"(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(?:[-+][0-9A-Za-z.-]+)?", args.version):
        raise SystemExit("Version invalide : utilise x.y.z.")
    if not (WEB_DIST / "index.html").is_file():
        raise SystemExit("web/dist/index.html absent : lance d'abord le build Web.")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUTPUT_DIR / f"agora-android-{args.version}.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for path in sorted(WEB_DIST.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(WEB_DIST).as_posix())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"Paquet : {target}")
    print(f"Version : {args.version}")
    print(f"SHA-256 : {digest}")


if __name__ == "__main__":
    main()
