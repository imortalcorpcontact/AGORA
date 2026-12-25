#!/usr/bin/env python3
"""Publish the freshly built web frontend as the next Android OTA bundle.

Run as root so the FastAPI service can read the archive and latest.json from
AGORA_MOBILE_UPDATE_DIR (the same directory configured in backend settings).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

VERSION_PATTERN = re.compile(r"^(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)$")


def version_tuple(value: str) -> tuple[int, int, int]:
    if not VERSION_PATTERN.fullmatch(value):
        raise SystemExit(f"Version OTA invalide dans latest.json : {value!r}")
    return tuple(int(part) for part in value.split("."))


def next_version(target_dir: Path) -> str:
    metadata_path = target_dir / "latest.json"
    baseline = "1.0.0"  # Version embarquée dans la première APK AGORA.
    if metadata_path.is_file():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            current = str(metadata["version"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise SystemExit(f"Impossible de lire {metadata_path}: {exc}") from exc
    else:
        current = baseline

    major, minor, patch = version_tuple(current)
    return f"{major}.{minor}.{patch + 1}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", required=True, type=Path, help="Dossier web/dist construit")
    parser.add_argument("--target-dir", required=True, type=Path, help="AGORA_MOBILE_UPDATE_DIR du backend")
    args = parser.parse_args()

    dist = args.dist.resolve()
    target_dir = args.target_dir.resolve()
    if not (dist / "index.html").is_file():
        raise SystemExit(f"{dist}/index.html absent : lance d'abord le build Web.")
    target_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(target_dir, 0o755)

    files = sorted(path for path in dist.rglob("*") if path.is_file() and not path.is_symlink())
    if not files:
        raise SystemExit(f"Aucun fichier à publier dans {dist}.")

    version = next_version(target_dir)
    destination = target_dir / f"{version}.zip"

    with tempfile.NamedTemporaryFile(dir=target_dir, prefix=".agora-ota-", suffix=".zip", delete=False) as handle:
        temporary_zip = Path(handle.name)
    try:
        with zipfile.ZipFile(temporary_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
            for path in files:
                archive.write(path, path.relative_to(dist).as_posix())
        checksum = hashlib.sha256(temporary_zip.read_bytes()).hexdigest()
        os.chmod(temporary_zip, 0o644)
        os.replace(temporary_zip, destination)
    finally:
        temporary_zip.unlink(missing_ok=True)

    metadata = {"version": version, "checksum": checksum}
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=target_dir, prefix=".agora-latest-", delete=False
    ) as handle:
        json.dump(metadata, handle, separators=(",", ":"))
        handle.write("\n")
        temporary_metadata = Path(handle.name)
    try:
        os.chmod(temporary_metadata, 0o644)
        os.replace(temporary_metadata, target_dir / "latest.json")
    finally:
        temporary_metadata.unlink(missing_ok=True)

    # The API serves only the current bundle. Remove superseded archives to
    # prevent old Web bundles from accumulating on the Raspberry Pi.
    for old_bundle in target_dir.glob("*.zip"):
        if old_bundle != destination:
            old_bundle.unlink(missing_ok=True)

    print(f"OTA AGORA publiée : {version}")
    print(f"Archive : {destination}")
    print(f"SHA-256 : {checksum}")


if __name__ == "__main__":
    main()
