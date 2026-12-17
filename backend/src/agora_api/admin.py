from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff
from agora_api.database import get_db
from agora_api.models import PlatformRole, User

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
    users = db.scalars(select(User).where(User.verification_status == "pending").order_by(User.created_at.asc()).limit(200)).all()
    return [{
        "id": str(item.id), "email": item.email, "username": item.username,
        "handle": item.handle, "account_type": item.account_type,
        "created_at": item.created_at.isoformat(), "email_verified": item.email_verified_at is not None,
    } for item in users]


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
