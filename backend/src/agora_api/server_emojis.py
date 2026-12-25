from __future__ import annotations

import hashlib
import re
import secrets
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agora_api.auth import require_verified
from agora_api.database import get_db
from agora_api.file_validation import FileValidationError, store_private_file, validate_image
from agora_api.models import Attachment, ServerEmoji, ServerMember, User, utc_now
from agora_api.settings import settings
from agora_api.social import can

router = APIRouter(prefix="/servers/{server_id}/emojis", tags=["server-emojis"])
DB = Depends(get_db)
VERIFIED = Depends(require_verified)
EMOJI_UPLOAD = File(...)
MAX_EMOJIS_PER_SERVER = 50
MAX_EMOJI_BYTES = 256 * 1024
ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}


def require_emoji_manager(server_id: UUID, user: User, db: Session) -> None:
    if not can(server_id, user.id, "manage_emojis_and_stickers", db):
        raise HTTPException(status_code=403, detail="Permission de gestion des émojis manquante.")


def serialize_emoji(item: ServerEmoji) -> dict:
    return {
        "id": str(item.id),
        "name": item.name,
        "url": f"/api/v1/servers/{item.server_id}/emojis/{item.id}/image",
    }


@router.get("")
def list_server_emojis(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    rows = db.scalars(select(ServerEmoji).where(ServerEmoji.server_id == server_id).order_by(ServerEmoji.name.asc())).all()
    return [serialize_emoji(item) for item in rows]


@router.post("", status_code=201)
async def create_server_emoji(
    server_id: UUID,
    name: str,
    file: UploadFile = EMOJI_UPLOAD,
    user: User = VERIFIED,
    db: Session = DB,
):
    require_emoji_manager(server_id, user, db)
    normalized = re.sub(r"[^a-z0-9_]", "_", name.strip().lower())[:32].strip("_")
    if len(normalized) < 2:
        raise HTTPException(status_code=422, detail="Le nom doit contenir au moins 2 caractères.")
    if db.scalar(select(ServerEmoji.id).where(ServerEmoji.server_id == server_id, ServerEmoji.name == normalized)):
        raise HTTPException(status_code=409, detail="Un émoji porte déjà ce nom dans ce serveur.")
    count = db.scalar(select(func.count()).select_from(ServerEmoji).where(ServerEmoji.server_id == server_id)) or 0
    if count >= MAX_EMOJIS_PER_SERVER:
        raise HTTPException(status_code=409, detail=f"Limite de {MAX_EMOJIS_PER_SERVER} émojis personnalisés par serveur atteinte.")
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Formats acceptés : PNG, JPEG, WebP et GIF.")
    data = await file.read(MAX_EMOJI_BYTES + 1)
    if not data or len(data) > MAX_EMOJI_BYTES:
        raise HTTPException(status_code=413, detail="Un émoji ne peut pas dépasser 256 Ko.")
    try:
        validate_image(data, mime)
    except FileValidationError as exc:
        raise HTTPException(status_code=415, detail="Fichier image invalide.") from exc
    key = secrets.token_hex(24)
    settings.attachment_dir.mkdir(parents=True, exist_ok=True)
    store_private_file(settings.attachment_dir, key, data)
    attachment = Attachment(
        id=uuid4(), uploader_id=user.id, filename=Path(file.filename or normalized).name[:255],
        storage_key=key, mime_type=mime, byte_size=len(data), sha256=hashlib.sha256(data).hexdigest(),
    )
    item = ServerEmoji(id=uuid4(), server_id=server_id, attachment_id=attachment.id,
                       name=normalized, creator_user_id=user.id, created_at=utc_now())
    db.add_all([attachment, item])
    try:
        db.commit()
    except Exception:
        db.rollback()
        (settings.attachment_dir / key).unlink(missing_ok=True)
        raise
    return serialize_emoji(item)


@router.get("/{emoji_id}/image")
def get_server_emoji_image(server_id: UUID, emoji_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    item = db.get(ServerEmoji, emoji_id)
    if item is None or item.server_id != server_id:
        raise HTTPException(status_code=404, detail="Émoji introuvable.")
    attachment = db.get(Attachment, item.attachment_id)
    if attachment is None:
        raise HTTPException(status_code=404, detail="Image indisponible.")
    path = settings.attachment_dir / attachment.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image indisponible.")
    return FileResponse(path, media_type=attachment.mime_type, headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})


@router.delete("/{emoji_id}")
def delete_server_emoji(server_id: UUID, emoji_id: UUID, user: User = VERIFIED, db: Session = DB):
    require_emoji_manager(server_id, user, db)
    item = db.get(ServerEmoji, emoji_id)
    if item is None or item.server_id != server_id:
        raise HTTPException(status_code=404, detail="Émoji introuvable.")
    db.delete(item)
    db.commit()
    return {"deleted": True}
