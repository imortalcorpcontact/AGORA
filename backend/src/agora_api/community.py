# ruff: noqa: I001
from __future__ import annotations

from datetime import UTC, datetime\nimport re
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agora_api.auth import require_verified
from agora_api.database import get_db
from agora_api.models import Attachment, Message, Server, ServerJoinRequest, ServerMember, User, UserSanction\nfrom agora_api.features import ServerWordFilter
from agora_api.social import can, notify

router = APIRouter(tags=["community"])
DB = Depends(get_db)
VERIFIED_USER_DEPENDENCY = Depends(require_verified)


def active_sanctions(user_id: UUID, db: Session) -> list[UserSanction]:
    now = datetime.now(UTC)
    return db.scalars(select(UserSanction).where(
        UserSanction.target_user_id == user_id, UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    )).all()


def enforce_not_banned(user: User, db: Session) -> None:
    if any(item.sanction_type in {"temporary_ban", "permanent_ban"} for item in active_sanctions(user.id, db)):
        raise HTTPException(status_code=403, detail="Ton compte est suspendu. Contacte l'assistance AGORA.")


class ServerInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=1000)
    visibility: str = "public"
    category: str = Field(default="", max_length=80)
    subcategory: str = Field(default="", max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=10)


class MessageInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


@router.post("/servers", status_code=201)
def create_server(payload: ServerInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if payload.visibility not in {"public", "private", "request"}:
        raise HTTPException(status_code=422, detail="Visibilité invalide.")
    clean_tags = list(dict.fromkeys(tag.strip().lstrip("#")[:30] for tag in payload.tags if tag.strip()))
    if len(clean_tags) > 10 or any(not tag for tag in clean_tags):
        raise HTTPException(status_code=422, detail="Tags invalides : 10 maximum.")
    server = Server(
        id=uuid4(), owner_user_id=user.id, name=payload.name.strip(),
        description=payload.description.strip(), visibility=payload.visibility,
        category=payload.category.strip(), subcategory=payload.subcategory.strip(),
        tags=",".join(clean_tags),
    )
    db.add(server)
    db.flush()
    db.add(ServerMember(server_id=server.id, user_id=user.id, role="owner"))
    db.commit()
    return {"id": str(server.id), "name": server.name, "description": server.description, "visibility": server.visibility, "category": server.category, "subcategory": server.subcategory, "tags": clean_tags, "creator": user.username}


@router.get("/servers")
def list_servers(user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    servers = db.scalars(select(Server).where(
        (Server.visibility == "public") | (Server.id.in_(select(ServerMember.server_id).where(ServerMember.user_id == user.id)))
    ).order_by(Server.created_at.desc()).limit(100)).all()
    return [{"id": str(s.id), "name": s.name, "description": s.description, "visibility": s.visibility} for s in servers]


@router.get("/directory/servers")
def search_public_servers(q: str = Query(default="", max_length=100), category: str = Query(default="", max_length=80), subcategory: str = Query(default="", max_length=100), user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    statement = select(Server, User).join(User, User.id == Server.owner_user_id).where(Server.visibility == "public")
    if category:
        statement = statement.where(Server.category == category)
    if subcategory:
        statement = statement.where(Server.subcategory == subcategory)
    if q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(or_(Server.name.ilike(pattern), User.username.ilike(pattern), User.handle.ilike(pattern), Server.tags.ilike(pattern)))
    rows = db.execute(statement.order_by(Server.created_at.desc()).limit(100)).all()
    return [{"id": str(s.id), "name": s.name, "description": s.description, "visibility": s.visibility, "category": s.category, "subcategory": s.subcategory, "tags": [tag for tag in s.tags.split(",") if tag], "creator": owner.username, "creator_handle": owner.handle} for s, owner in rows]


@router.post("/servers/{server_id}/join")
def join_server(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    server = db.get(Server, server_id)
    if server is None or server.visibility == "private":
        raise HTTPException(status_code=404, detail="Serveur introuvable ou privé.")
    if db.get(ServerMember, (server_id, user.id)) is not None:
        return {"server_id": str(server_id), "joined": True}
    if server.visibility == "request":
        pending = db.scalar(select(ServerJoinRequest).where(
            ServerJoinRequest.server_id == server_id, ServerJoinRequest.user_id == user.id,
            ServerJoinRequest.status == "pending",
        ))
        if pending is None:
            db.add(ServerJoinRequest(server_id=server_id, user_id=user.id, status="pending"))
            db.commit()
        return {"server_id": str(server_id), "joined": False, "request_pending": True}
    db.add(ServerMember(server_id=server_id, user_id=user.id, role="member"))
    db.commit()
    return {"server_id": str(server_id), "joined": True}


@router.get("/servers/{server_id}/messages")
def list_messages(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if not can(server_id, user.id, "read_messages", db):
        raise HTTPException(status_code=403, detail="Permission de lecture manquante.")
    messages = db.scalars(select(Message).where(Message.server_id == server_id, Message.deleted_at.is_(None)).order_by(Message.created_at.asc()).limit(200)).all()
    return [{"id": str(m.id), "author_id": str(m.author_user_id), "content": m.content, "created_at": m.created_at.isoformat(),
             "attachments": [{"id": str(a.id), "filename": a.filename, "url": f"/api/v1/files/{a.id}"} for a in db.scalars(select(Attachment).where(Attachment.message_id == m.id)).all()]}
            for m in messages]


@router.post("/servers/{server_id}/messages", status_code=201)
def send_message(server_id: UUID, payload: MessageInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if any(item.sanction_type == "temporary_restriction" for item in active_sanctions(user.id, db)):
        raise HTTPException(status_code=403, detail="L'envoi de messages est temporairement restreint.")
    if not can(server_id, user.id, "send_messages", db):
        raise HTTPException(status_code=403, detail="Permission d’envoi manquante.")
    blocked = db.scalars(select(ServerWordFilter.normalized_word).where(ServerWordFilter.server_id == server_id)).all()\n    normalized_content = payload.content.casefold()\n    if any(re.search(r"(?<!\\w)" + re.escape(word) + r"(?!\\w)", normalized_content) for word in blocked):\n        raise HTTPException(status_code=422, detail="Ton message contient un terme interdit par la modération de ce serveur.")\n    message = Message(id=uuid4(), server_id=server_id, author_user_id=user.id, content=payload.content.strip())
    db.add(message)
    db.flush()
    recipients = db.scalars(select(ServerMember.user_id).where(
        ServerMember.server_id == server_id, ServerMember.user_id != user.id
    )).all()
    for recipient_id in recipients:
        notify(db, recipient_id, "server_message", "Nouveau message", f"{user.username} a écrit dans un serveur.", {"server_id": str(server_id)})
    db.commit()
    return {"id": str(message.id), "content": message.content, "created_at": message.created_at.isoformat()}


@router.delete("/messages/{message_id}")
def delete_own_message(message_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if message.author_user_id != user.id and not can(message.server_id, user.id, "manage_messages", db):
        raise HTTPException(status_code=403, detail="Tu ne peux supprimer que tes propres messages ou disposer de la permission de modération.")
    message.deleted_at = datetime.now(UTC)
    db.commit()
    return {"id": str(message.id), "deleted": True}
