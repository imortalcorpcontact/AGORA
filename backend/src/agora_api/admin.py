from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff
from agora_api.database import get_db
from agora_api.models import PlatformRole, SchoolCardEvidence, User
from agora_api.settings import settings

router = APIRouter(prefix="/admin", tags=["administration"])
DB = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(current_user)


class RoleChange(BaseModel):
    user_id: str = Field(min_length=36, max_length=36)
    role: str = Field(pattern=r"^(moderator|admin)$")


@router.get("/users/pending")
def pending_users(actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs.")
    users = db.scalars(
        select(User)
        .where(User.verification_status == "pending")
        .order_by(User.created_at.asc())
        .limit(200)
    ).all()
    user_ids = [item.id for item in users]
    evidence_user_ids = set(
        db.scalars(
            select(SchoolCardEvidence.user_id).where(SchoolCardEvidence.user_id.in_(user_ids))
        ).all()
    ) if user_ids else set()
    return [
        {
            "id": str(item.id),
            "email": item.email,
            "username": item.username,
            "handle": item.handle,
            "account_type": item.account_type,
            "created_at": item.created_at.isoformat(),
            "email_verified": item.email_verified_at is not None,
            "school_card_uploaded": item.id in evidence_user_ids,
        }
        for item in users
    ]


@router.get("/users/{user_id}/school-card")
def get_school_card(user_id: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    evidence = db.scalar(
        select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == target.id)
    )
    if evidence is None:
        raise HTTPException(status_code=404, detail="Carte scolaire indisponible.")
    root = settings.school_card_dir.resolve()
    file_path = (root / evidence.storage_key).resolve()
    if file_path.parent != root or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Carte scolaire indisponible.")
    return FileResponse(
        file_path,
        media_type=evidence.mime_type,
        filename=f"carte-scolaire-{target.id}",
        content_disposition_type="inline",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.post("/roles", status_code=201)
def grant_role(payload: RoleChange, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent attribuer les rôles du personnel.")
    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    existing = db.scalar(select(PlatformRole).where(PlatformRole.user_id == target.id, PlatformRole.role == payload.role))
    if existing is None:
        db.add(PlatformRole(user_id=target.id, role=payload.role))
        db.commit()
    return {"user_id": str(target.id), "role": payload.role}


@router.delete("/roles/{user_id}/{role}")
def revoke_role(user_id: str, role: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent retirer les rôles du personnel.")
    if role not in {"moderator", "admin"}:
        raise HTTPException(status_code=403, detail="Le rôle fondateur ne peut pas être retiré.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    assignment = db.scalar(select(PlatformRole).where(PlatformRole.user_id == target.id, PlatformRole.role == role))
    if assignment is not None:
        db.delete(assignment)
        db.commit()
    return {"user_id": str(target.id), "role": role, "revoked": True}


@router.get("/users")
def all_users(actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Accès réservé aux fondateurs.")
    users = db.scalars(select(User).order_by(User.created_at.desc()).limit(500)).all()
    return [{
        "id": str(item.id), "email": item.email, "username": item.username,
        "handle": item.handle, "verification_status": item.verification_status,
        "created_at": item.created_at.isoformat(),
        "roles": sorted(db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == item.id)).all()),
    } for item in users]
