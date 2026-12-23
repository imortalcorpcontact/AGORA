# ruff: noqa: I001
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agora_api.auth import platform_roles, require_verified
from agora_api.database import get_db
from agora_api.models import Attachment, Message, Server, ServerChannel, ServerJoinRequest, ServerMember, User, UserSanction, VoiceRoom, SpamEvent, MessageReply
from agora_api.features import ClassEnrollment, Classroom
from agora_api.features import ServerWordFilter
from agora_api.social import can, notify

router = APIRouter(tags=["community"])
DB = Depends(get_db)
VERIFIED_USER_DEPENDENCY = Depends(require_verified)

MAX_JOINED_SERVERS = 100


def enforce_server_membership_limit(user: User, db: Session) -> None:
    # Platform staff retain access for moderation and support duties.
    if platform_roles(user.id, db).intersection({"founder", "admin"}):
        return
    joined = db.scalar(select(__import__("sqlalchemy").func.count()).select_from(ServerMember).where(
        ServerMember.user_id == user.id,
    )) or 0
    if joined >= MAX_JOINED_SERVERS:
        raise HTTPException(
            status_code=409,
            detail=f"Tu as atteint la limite de {MAX_JOINED_SERVERS} serveurs. Quitte un serveur avant d'en rejoindre un autre.",
        )


def active_sanctions(user_id: UUID, db: Session) -> list[UserSanction]:
    now = datetime.now(UTC)
    return db.scalars(select(UserSanction).where(
        UserSanction.target_user_id == user_id, UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    )).all()


def check_message_spam(user: User, content: str, db: Session) -> None:
    now = datetime.now(UTC)
    recent = db.scalars(select(Message).where(
        Message.author_user_id == user.id,
        Message.created_at >= now - timedelta(seconds=10),
        Message.deleted_at.is_(None),
    ).order_by(Message.created_at.desc()).limit(10)).all()
    repeated = sum(1 for item in recent if item.content.strip().casefold() == content.strip().casefold())
    if len(recent) >= 5 or repeated >= 2:
        db.add(SpamEvent(user_id=user.id, event_type="message_rate_or_duplicate",
                         details=f"{len(recent)} messages / 10s; repeated={repeated}"))
        db.commit()
        raise HTTPException(status_code=429, detail="Envoi trop rapide ou message répétitif. Réessaie dans quelques instants.")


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
    join_questions: list[str] = Field(default_factory=list, max_length=8)


class JoinRequestInput(BaseModel):
    answers: list[str] = Field(default_factory=list, max_length=8)


class MessageInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class ChannelInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    channel_type: str = Field(pattern="^(text|voice)$")


@router.post("/servers", status_code=201)
def create_server(payload: ServerInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    enforce_server_membership_limit(user, db)
    if payload.visibility not in {"public", "private", "request"}:
        raise HTTPException(status_code=422, detail="Visibilité invalide.")
    enrollment = db.scalar(
        select(ClassEnrollment).where(ClassEnrollment.user_id == user.id)
        .order_by(ClassEnrollment.created_at.desc())
    )
    if enrollment is None:
        raise HTTPException(status_code=403, detail="Tu dois être inscrit dans une classe d'un établissement vérifié pour y créer un serveur.")
    classroom = db.get(Classroom, enrollment.classroom_id)
    if classroom is None:
        raise HTTPException(status_code=403, detail="Ton établissement vérifié est introuvable. Contacte l'équipe AGORA.")
    if not user.school_establishment or classroom.establishment != user.school_establishment:
        raise HTTPException(status_code=403, detail="Tu peux uniquement créer un serveur dans ton établissement vérifié.")
    clean_tags = list(dict.fromkeys(tag.strip().lstrip("#")[:30] for tag in payload.tags if tag.strip()))
    if len(clean_tags) > 10 or any(not tag for tag in clean_tags):
        raise HTTPException(status_code=422, detail="Tags invalides : 10 maximum.")
    server = Server(
        id=uuid4(), owner_user_id=user.id, school_establishment=classroom.establishment, name=payload.name.strip(),
        description=payload.description.strip(), visibility=payload.visibility,
        category=payload.category.strip(), subcategory=payload.subcategory.strip(),
        tags=",".join(clean_tags),
        join_questions_json=__import__("json").dumps([q.strip()[:300] for q in payload.join_questions if q.strip()], ensure_ascii=False),
    )
    db.add(server)
    db.flush()
    db.add(ServerMember(server_id=server.id, user_id=user.id, role="owner"))
    db.add(ServerChannel(server_id=server.id, name="general", channel_type="text", created_by=user.id))
    db.add(VoiceRoom(server_id=server.id, name="Vocal général", created_by=user.id))
    db.commit()
    return {"id": str(server.id), "name": server.name, "description": server.description, "visibility": server.visibility, "category": server.category, "subcategory": server.subcategory, "school_establishment": server.school_establishment, "tags": clean_tags, "join_questions": [q.strip()[:300] for q in payload.join_questions if q.strip()], "creator": user.username}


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
    statement = select(Server, User).join(User, User.id == Server.owner_user_id).where(Server.visibility.in_(["public", "request"]))
    if category:
        statement = statement.where(Server.category == category)
    if subcategory:
        statement = statement.where(Server.subcategory == subcategory)
    if q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(or_(Server.name.ilike(pattern), User.username.ilike(pattern), User.handle.ilike(pattern), Server.tags.ilike(pattern)))
    rows = db.execute(statement.order_by(Server.created_at.desc()).limit(100)).all()
    return [{"id": str(s.id), "name": s.name, "description": s.description, "visibility": s.visibility, "category": s.category, "subcategory": s.subcategory, "school_establishment": s.school_establishment, "tags": [tag for tag in s.tags.split(",") if tag], "join_questions": __import__("json").loads(s.join_questions_json or "[]"), "creator": owner.username, "creator_handle": owner.handle} for s, owner in rows]


@router.post("/servers/{server_id}/join")
def join_server(server_id: UUID, payload: JoinRequestInput | None = None, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    if db.get(ServerMember, (server_id, user.id)) is not None:
        return {"server_id": str(server_id), "joined": True}
    staff_roles = platform_roles(user.id, db)
    if staff_roles.intersection({"founder", "admin"}):
        db.add(ServerMember(server_id=server_id, user_id=user.id, role="member"))
        db.commit()
        return {"server_id": str(server_id), "joined": True, "staff_bypass": True}
    enforce_server_membership_limit(user, db)
    if server.visibility == "private":
        raise HTTPException(status_code=404, detail="Serveur introuvable ou privé.")
    if server.visibility == "request":
        existing = db.scalar(select(ServerJoinRequest).where(
            ServerJoinRequest.server_id == server_id, ServerJoinRequest.user_id == user.id,
        ))
        import json
        questions = json.loads(server.join_questions_json or "[]")
        answers = payload.answers if payload is not None else []
        if len(answers) != len(questions):
            raise HTTPException(status_code=422, detail="Réponds à toutes les questions du créateur avant d'envoyer ta demande.")
        if any(not isinstance(answer, str) or not answer.strip() or len(answer) > 1000 for answer in answers):
            raise HTTPException(status_code=422, detail="Chaque réponse doit contenir entre 1 et 1000 caractères.")
        if existing is None:
            db.add(ServerJoinRequest(server_id=server_id, user_id=user.id, status="pending", answers_json=json.dumps(answers, ensure_ascii=False)))
        elif existing.status != "pending":
            existing.status = "pending"
            existing.answers_json = json.dumps(answers, ensure_ascii=False)
            existing.created_at = datetime.now(UTC)
        db.commit()
        return {"server_id": str(server_id), "joined": False, "request_pending": True}
    db.add(ServerMember(server_id=server_id, user_id=user.id, role="member"))
    db.commit()
    return {"server_id": str(server_id), "joined": True}


@router.get("/servers/{server_id}/join-requests")
def list_join_requests(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    if not can(server_id, user.id, "manage_server", db):
        raise HTTPException(status_code=403, detail="Permission de gestion du serveur manquante.")
    requests = db.scalars(
        select(ServerJoinRequest).where(
            ServerJoinRequest.server_id == server_id,
            ServerJoinRequest.status == "pending",
        ).order_by(ServerJoinRequest.created_at.asc()).limit(200)
    ).all()
    result = []
    for item in requests:
        applicant = db.get(User, item.user_id)
        if applicant is not None:
            result.append({
                "id": str(item.id),
                "user_id": str(applicant.id),
                "username": applicant.username,
                "handle": applicant.handle,
                "answers": __import__("json").loads(item.answers_json or "[]"),
                "created_at": item.created_at.isoformat(),
            })
    return result


@router.post("/servers/{server_id}/join-requests/{request_id}")
def decide_join_request(
    server_id: UUID, request_id: UUID, decision: str = Query(..., pattern="^(approve|reject)$"),
    user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB,
):
    if decision not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Décision invalide.")
    if not can(server_id, user.id, "manage_server", db):
        raise HTTPException(status_code=403, detail="Permission de gestion du serveur manquante.")
    item = db.get(ServerJoinRequest, request_id)
    if item is None or item.server_id != server_id or item.status != "pending":
        raise HTTPException(status_code=404, detail="Demande introuvable ou déjà traitée.")
    if decision == "approve":
        applicant = db.get(User, item.user_id)
        if applicant is not None:
            enforce_server_membership_limit(applicant, db)
        if db.get(ServerMember, (server_id, item.user_id)) is None:
            db.add(ServerMember(server_id=server_id, user_id=item.user_id, role="member"))
        item.status = "approved"
        notify(db, item.user_id, "server_join_approved", "Demande acceptée",
               "Ta demande pour rejoindre le serveur a été acceptée.", {"server_id": str(server_id)})
    else:
        item.status = "rejected"
        notify(db, item.user_id, "server_join_rejected", "Demande refusée",
               "Ta demande pour rejoindre le serveur a été refusée.", {"server_id": str(server_id)})
    db.commit()
    return {"id": str(item.id), "status": item.status}


@router.get("/servers/{server_id}/channels")
def list_server_channels(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if not can(server_id, user.id, "view_channels", db):
        raise HTTPException(status_code=403, detail="Permission d'accès aux salons manquante.")
    text_channels = db.scalars(select(ServerChannel).where(
        ServerChannel.server_id == server_id
    ).order_by(ServerChannel.created_at.asc())).all()
    voice_channels = db.scalars(select(VoiceRoom).where(
        VoiceRoom.server_id == server_id
    ).order_by(VoiceRoom.created_at.asc())).all()
    if not text_channels and not voice_channels:
        db.add(ServerChannel(server_id=server_id, name="general", channel_type="text", created_by=user.id))
        db.add(VoiceRoom(server_id=server_id, name="Vocal général", created_by=user.id))
        db.commit()
        text_channels = db.scalars(select(ServerChannel).where(
            ServerChannel.server_id == server_id
        ).order_by(ServerChannel.created_at.asc())).all()
        voice_channels = db.scalars(select(VoiceRoom).where(
            VoiceRoom.server_id == server_id
        ).order_by(VoiceRoom.created_at.asc())).all()
    return [
        {"id": str(item.id), "name": item.name, "type": "text"}
        for item in text_channels
        if can(server_id, user.id, "view_channels", db, item.id, "text")
    ] + [
        {"id": str(item.id), "name": item.name, "type": "voice"}
        for item in voice_channels
        if can(server_id, user.id, "view_channels", db, item.id, "voice")
    ]


@router.post("/servers/{server_id}/channels", status_code=201)
def create_server_channel(server_id: UUID, payload: ChannelInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if not can(server_id, user.id, "manage_channels", db):
        raise HTTPException(status_code=403, detail="Seuls les responsables du serveur peuvent créer des salons.")
    if db.get(Server, server_id) is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    name = payload.name.strip().lower().replace(" ", "-")
    if payload.channel_type == "text":
        existing = db.scalar(select(ServerChannel.id).where(
            ServerChannel.server_id == server_id, ServerChannel.name == name,
            ServerChannel.channel_type == "text",
        ))
        if existing:
            raise HTTPException(status_code=409, detail="Ce salon existe déjà.")
        item = ServerChannel(server_id=server_id, name=name, channel_type="text", created_by=user.id)
    else:
        existing = db.scalar(select(VoiceRoom.id).where(
            VoiceRoom.server_id == server_id, VoiceRoom.name == name,
        ))
        if existing:
            raise HTTPException(status_code=409, detail="Ce salon vocal existe déjà.")
        item = VoiceRoom(server_id=server_id, name=name, created_by=user.id)
    db.add(item)
    db.commit()
    return {"id": str(item.id), "name": item.name, "type": payload.channel_type}


def reply_preview(message: Message, db: Session, user_id: UUID) -> dict | None:
    relation = db.scalar(select(MessageReply).where(MessageReply.message_id == message.id))
    if relation is None:
        return None
    parent = db.get(Message, relation.reply_to_message_id)
    if parent is None or parent.deleted_at is not None:
        return None
    if not can(parent.server_id, user_id, "view_channels", db, parent.channel_id, "text") or not can(parent.server_id, user_id, "read_messages", db, parent.channel_id, "text"):
        return None
    return {"id": str(parent.id), "content": parent.content}


@router.get("/servers/{server_id}/channels/{channel_id}/messages")
def list_channel_messages(server_id: UUID, channel_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    channel = db.get(ServerChannel, channel_id)
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    if not can(server_id, user.id, "view_channels", db, channel_id, "text") or not can(server_id, user.id, "read_messages", db, channel_id, "text"):
        raise HTTPException(status_code=403, detail="Permission de lecture des salons manquante.")
    channel_message_filter = Message.channel_id == channel_id
    if channel.name == "general":
        # Keep legacy server-wide messages visible in the default channel.
        channel_message_filter = or_(channel_message_filter, Message.channel_id.is_(None))
    messages = db.scalars(select(Message).where(
        Message.server_id == server_id,
        channel_message_filter,
        Message.deleted_at.is_(None),
    ).order_by(Message.created_at.asc()).limit(200)).all()
    authors = {person.id: person.username for person in db.scalars(
        select(User).where(User.id.in_({message.author_user_id for message in messages}))
    ).all()} if messages else {}
    return [{
        "id": str(m.id), "author_id": str(m.author_user_id),
        "author_username": authors.get(m.author_user_id, "Membre"), "content": m.content,
        "created_at": m.created_at.isoformat(),
        "reply_to": reply_preview(m, db, user.id),
        "attachments": [{
            "id": str(a.id), "filename": a.filename, "url": f"/api/v1/files/{a.id}"
        } for a in db.scalars(select(Attachment).where(Attachment.message_id == m.id)).all()],
    } for m in messages]


@router.post("/servers/{server_id}/channels/{channel_id}/messages", status_code=201)
def send_channel_message(server_id: UUID, channel_id: UUID, payload: MessageInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if any(item.sanction_type == "temporary_restriction" for item in active_sanctions(user.id, db)):
        raise HTTPException(status_code=403, detail="L'envoi de messages est temporairement restreint.")
    channel = db.get(ServerChannel, channel_id)
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    if not can(server_id, user.id, "view_channels", db, channel_id, "text") or not can(server_id, user.id, "send_messages", db, channel_id, "text"):
        raise HTTPException(status_code=403, detail="Permission d’envoi dans les salons manquante.")
    blocked = db.scalars(select(ServerWordFilter.normalized_word).where(ServerWordFilter.server_id == server_id)).all()
    normalized_content = payload.content.casefold()
    if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", normalized_content) for word in blocked):
        raise HTTPException(status_code=422, detail="Ton message contient un terme interdit par la modération de ce serveur.")
    check_message_spam(user, payload.content, db)
    message = Message(server_id=server_id, channel_id=channel_id, author_user_id=user.id, content=payload.content.strip())
    db.add(message)
    db.flush()
    recipients = db.scalars(select(ServerMember.user_id).where(
        ServerMember.server_id == server_id, ServerMember.user_id != user.id
    )).all()
    for recipient_id in recipients:
        notify(db, recipient_id, "server_message", "Nouveau message", f"{user.username} a écrit dans un serveur.", {"server_id": str(server_id)})
    db.commit()
    return {"id": str(message.id), "content": message.content, "created_at": message.created_at.isoformat()}


@router.get("/servers/{server_id}/messages")
def list_messages(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if not can(server_id, user.id, "view_channels", db) or not can(server_id, user.id, "read_messages", db):
        raise HTTPException(status_code=403, detail="Permission de lecture des salons manquante.")
    messages = db.scalars(select(Message).where(Message.server_id == server_id, Message.deleted_at.is_(None)).order_by(Message.created_at.asc()).limit(200)).all()
    return [{"id": str(m.id), "author_id": str(m.author_user_id), "content": m.content, "created_at": m.created_at.isoformat(),
             "attachments": [{"id": str(a.id), "filename": a.filename, "url": f"/api/v1/files/{a.id}"} for a in db.scalars(select(Attachment).where(Attachment.message_id == m.id)).all()]}
            for m in messages]


@router.post("/servers/{server_id}/messages", status_code=201)
def send_message(server_id: UUID, payload: MessageInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    enforce_not_banned(user, db)
    if any(item.sanction_type == "temporary_restriction" for item in active_sanctions(user.id, db)):
        raise HTTPException(status_code=403, detail="L'envoi de messages est temporairement restreint.")
    if not can(server_id, user.id, "view_channels", db) or not can(server_id, user.id, "send_messages", db):
        raise HTTPException(status_code=403, detail="Permission d’envoi dans les salons manquante.")
    blocked = db.scalars(select(ServerWordFilter.normalized_word).where(ServerWordFilter.server_id == server_id)).all()
    normalized_content = payload.content.casefold()
    if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", normalized_content) for word in blocked):
        raise HTTPException(status_code=422, detail="Ton message contient un terme interdit par la modération de ce serveur.")
    check_message_spam(user, payload.content, db)
    message = Message(id=uuid4(), server_id=server_id, author_user_id=user.id, content=payload.content.strip())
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
