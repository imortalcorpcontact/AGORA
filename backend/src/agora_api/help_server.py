from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.auth import platform_roles, require_verified
from agora_api.database import get_db
from agora_api.models import PlatformAuditEvent, PlatformSetting, Server, ServerMember, User

router = APIRouter(tags=["official-help-server"])
DB = Depends(get_db)
VERIFIED = Depends(require_verified)


class HelpServerInput(BaseModel):
    server_id: UUID | None = None


def get_help_server(db: Session) -> Server | None:
    setting = db.get(PlatformSetting, "official_help_server_id")
    if setting is None or not setting.value:
        return None
    try:
        server_id = UUID(setting.value)
    except ValueError:
        return None
    return db.get(Server, server_id)


@router.get("/platform/help-server")
def read_help_server(user: User = VERIFIED, db: Session = DB):
    server = get_help_server(db)
    return {
        "configured": server is not None,
        "server": None if server is None else {
            "id": str(server.id), "name": server.name, "description": server.description
        },
    }


@router.put("/platform/help-server")
def set_help_server(payload: HelpServerInput, user: User = VERIFIED, db: Session = DB):
    if "founder" not in platform_roles(user.id, db):
        raise HTTPException(status_code=403, detail="Action réservée aux fondateurs AGORA.")
    server = db.get(Server, payload.server_id) if payload.server_id else None
    if payload.server_id is not None and server is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    setting = db.get(PlatformSetting, "official_help_server_id")
    if payload.server_id is None:
        if setting is not None:
            db.delete(setting)
        event = "official_help_server_disabled"
    else:
        if setting is None:
            setting = PlatformSetting(key="official_help_server_id", value=str(server.id), updated_by=user.id)
            db.add(setting)
        else:
            setting.value = str(server.id)
            setting.updated_by = user.id
        event = "official_help_server_changed"
        # Enroll every already-verified account immediately, not only on next login.
        verified_users = db.scalars(select(User).where(User.verification_status == "verified")).all()
        for member in verified_users:
            if db.get(ServerMember, (server.id, member.id)) is None:
                db.add(ServerMember(server_id=server.id, user_id=member.id, role="member"))
    db.add(PlatformAuditEvent(
        actor_user_id=user.id, event_type=event, reason="Configuration du serveur d'aide officiel",
        details='{"server_id":' + ('null' if server is None else '"' + str(server.id) + '"') + '}',
    ))
    db.commit()
    return {"configured": server is not None, "server_id": str(server.id) if server else None}
