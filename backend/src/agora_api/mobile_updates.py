from __future__ import annotations

import hashlib
import json
import re
import stat
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff
from agora_api.database import get_db
from agora_api.models import User
from agora_api.settings import settings

router = APIRouter(prefix="/mobile-updates", tags=["mobile updates"])
DB = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(current_user)
BUNDLE_FILE = File(...)
VERSION_FORM = Form(...)
MAX_BUNDLE_BYTES = 100 * 1024 * 1024
MAX_UNPACKED_BYTES = 300 * 1024 * 1024
VERSION_PATTERN = re.compile(r"^(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)$")


class UpdateCheck(BaseModel):
    version_name: str = Field(default="0.0.0", max_length=64)
    version_build: str = Field(default="", max_length=64)
    version_os: str = Field(default="", max_length=64)
    plugin_version: str = Field(default="", max_length=64)
    platform: str = Field(default="", max_length=32)
    app_id: str = Field(default="", max_length=128)
    device_id: str = Field(default="", max_length=128)


def _version_key(value: str) -> tuple[int, int, int]:
    if not VERSION_PATTERN.fullmatch(value):
        raise HTTPException(status_code=422, detail="Version mobile invalide.")
    return tuple(int(part) for part in value.split("."))


def _metadata_path() -> Path:
    return settings.mobile_update_dir / "latest.json"


def _read_latest() -> dict | None:
    try:
        value = json.loads(_metadata_path().read_text(encoding="utf-8"))
        if not isinstance(value, dict) or not VERSION_PATTERN.fullmatch(str(value.get("version", ""))):
            return None
        return value
    except (OSError, ValueError, TypeError):
        return None


@router.post("/check")
def check_for_update(payload: UpdateCheck):
    if payload.app_id != "fr.agora.mobile" or payload.platform.lower() != "android":
        raise HTTPException(status_code=404, detail="Application mobile inconnue.")
    latest = _read_latest()
    if latest is None:
        return {
            "version": payload.version_name,
            "url": "",
            "checksum": "",
            "message": "Aucune mise à jour publiée.",
            "error": "no_new_version_available",
        }
    if _version_key(latest["version"]) <= _version_key(payload.version_name):
        return {
            "version": payload.version_name,
            "url": "",
            "checksum": "",
            "message": "Application déjà à jour.",
            "error": "no_new_version_available",
        }
    base = settings.public_web_url.rstrip("/")
    return {
        "version": latest["version"],
        "url": f"{base}{settings.api_prefix}/mobile-updates/bundles/{latest['version']}.zip",
        "checksum": latest["checksum"],
        "message": "Mise à jour AGORA disponible.",
    }


@router.get("/bundles/{version}.zip")
def download_bundle(version: str):
    if not VERSION_PATTERN.fullmatch(version):
        raise HTTPException(status_code=404, detail="Mise à jour introuvable.")
    latest = _read_latest()
    if latest is None or latest.get("version") != version:
        raise HTTPException(status_code=404, detail="Mise à jour introuvable.")
    path = (settings.mobile_update_dir / f"{version}.zip").resolve()
    if path.parent != settings.mobile_update_dir.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Mise à jour introuvable.")
    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"agora-android-{version}.zip",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/publish", status_code=201)
def publish_bundle(
    version: str = VERSION_FORM,
    bundle: UploadFile = BUNDLE_FILE,
    actor: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent publier une mise à jour mobile.")
    new_key = _version_key(version)
    latest = _read_latest()
    if latest and new_key <= _version_key(latest["version"]):
        raise HTTPException(status_code=409, detail="La version doit être supérieure à la version publiée.")
    raw = bundle.file.read(MAX_BUNDLE_BYTES + 1)
    if len(raw) > MAX_BUNDLE_BYTES:
        raise HTTPException(status_code=413, detail="Le paquet de mise à jour dépasse 100 Mo.")
    try:
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 10_000 or "index.html" not in archive.namelist():
                raise HTTPException(status_code=422, detail="Archive invalide : index.html doit être à la racine.")
            unpacked = 0
            for entry in entries:
                member = PurePosixPath(entry.filename.replace(chr(92), "/"))
                mode = entry.external_attr >> 16
                if (member.is_absolute() or ".." in member.parts or (member.parts and ":" in member.parts[0])
                        or stat.S_ISLNK(mode)):
                    raise HTTPException(status_code=422, detail="Archive invalide : chemin interdit.")
                unpacked += entry.file_size
                if unpacked > MAX_UNPACKED_BYTES:
                    raise HTTPException(status_code=413, detail="Archive décompressée trop volumineuse.")
            if archive.testzip() is not None:
                raise HTTPException(status_code=422, detail="Archive ZIP corrompue.")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=422, detail="Le fichier envoyé n'est pas une archive ZIP valide.") from exc

    root = settings.mobile_update_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    checksum = hashlib.sha256(raw).hexdigest()
    destination = root / f"{version}.zip"
    with tempfile.NamedTemporaryFile(dir=root, prefix=".upload-", delete=False) as temp:
        temp.write(raw)
        temporary = Path(temp.name)
    temporary.replace(destination)
    metadata = {"version": version, "checksum": checksum}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, prefix=".latest-", delete=False) as temp:
        json.dump(metadata, temp, separators=(",", ":"))
        metadata_temp = Path(temp.name)
    metadata_temp.replace(_metadata_path())
    return {"published": True, **metadata}
