# ruff: noqa: I001
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from agora_api.auth import platform_roles, require_verified
from agora_api.database import get_db
from agora_api.models import (
    AppNotification, Attachment, DirectConversation, DirectMessage, FriendRequest, Message,
    ForumReply, ForumTopic, ServerInvite, ServerMember, ServerPermission, ServerMemberRole, ServerRole, ServerChannelPermission, PlatformRole, PlatformSetting, User, UserBadge, UserProfile, VoiceRoom,
)
from agora_api.file_validation import (
    FileValidationError,
    store_private_file,
    validate_image,
    validate_pdf,
    validate_text,
    validate_zip,
)
from agora_api.settings import settings

router = APIRouter(tags=["social", "messaging", "files", "server-permissions"])
DB = Depends(get_db)
VERIFIED = Depends(require_verified)
ROLE_BADGE_PRIORITY = {
    "founder": 0, "admin": 10, "moderator": 20, "cpe": 30,
    "teacher": 40, "school_admin": 50, "school_staff": 60,
    "parent": 70, "student": 100,
}


MAX_UPLOAD = 25 * 1024 * 1024
ALLOWED_MIME = {"image/png", "image/jpeg", "image/webp", "image/gif", "application/pdf", "text/plain",
                "application/zip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation"}


def notify(db: Session, recipient: UUID, kind: str, title: str, body: str = "", payload: dict | None = None) -> None:
    db.add(AppNotification(id=uuid4(), recipient_id=recipient, kind=kind, title=title,
                           body=body[:500], payload=json.dumps(payload or {})[:2000]))


def decode_permission_set(raw: str | None) -> set[str]:
    """Decode only the list format written by the permission editor."""
    try:
        decoded = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return set()
    if not isinstance(decoded, list):
        return set()
    return {value for value in decoded if isinstance(value, str)}


def member_role(server_id: UUID, user_id: UUID, db: Session) -> str:
    member = db.get(ServerMember, (server_id, user_id))
    if member is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    return member.role


def can(server_id: UUID, user_id: UUID, permission: str, db: Session,
        channel_id: UUID | None = None, channel_type: str = "text") -> bool:
    legacy_role = member_role(server_id, user_id, db)
    if legacy_role in {"owner", "admin"}:
        return True

    legacy_override = db.scalar(select(ServerPermission.allowed).where(
        ServerPermission.server_id == server_id, ServerPermission.role == legacy_role,
        ServerPermission.permission == permission,
    ))
    base_allowed = bool(legacy_override) if legacy_override is not None else (
        permission in {"view_channels", "read_messages", "send_messages", "upload_files", "join_voice"}
        and legacy_role in {"member", "moderator"}
    )

    assigned_ids = db.scalars(select(ServerMemberRole.role_id).where(
        ServerMemberRole.server_id == server_id, ServerMemberRole.user_id == user_id,
    )).all()
    assigned_roles = db.scalars(select(ServerRole).where(
        ServerRole.server_id == server_id, ServerRole.id.in_(assigned_ids),
    )).all() if assigned_ids else []
    granted = set()
    for custom_role in assigned_roles:
        try:
            decoded = json.loads(custom_role.permissions or "[]")
        except (TypeError, ValueError):
            continue
        if isinstance(decoded, list):
            granted.update(value for value in decoded if isinstance(value, str))
    aliases = {
        "read_messages": "read_history",
        "upload_files": "attach_files",
        "invite_members": "create_invite",
        "join_voice": "connect",
    }
    granted_internal = granted | {internal for internal, public in aliases.items() if public in granted}
    # Legacy data may contain an administrator grant created before this
    # capability was restricted to owners. Never let a custom role bypass
    # channel overrides or permission checks for a non-owner.
    if "administrator" in granted and legacy_role == "owner":
        return True
    base_allowed = base_allowed or permission in granted_internal
    if channel_id is None:
        return base_allowed

    overrides = db.scalars(select(ServerChannelPermission).where(
        ServerChannelPermission.server_id == server_id,
        ServerChannelPermission.channel_id == channel_id,
        ServerChannelPermission.channel_type == channel_type,
    )).all()
    role_ids = {str(role.id) for role in assigned_roles}
    everyone_denied: set[str] = set()
    everyone_allowed: set[str] = set()
    role_denied: set[str] = set()
    role_allowed: set[str] = set()
    member_denied: set[str] = set()
    member_allowed: set[str] = set()
    for row in overrides:
        allow_set = decode_permission_set(row.allow_permissions)
        deny_set = decode_permission_set(row.deny_permissions)
        if row.target_type == "everyone":
            everyone_denied.update(deny_set)
            everyone_allowed.update(allow_set)
        elif row.target_type == "role" and str(row.target_id) in role_ids:
            role_denied.update(deny_set)
            role_allowed.update(allow_set)
        elif row.target_type == "member" and row.target_id == user_id:
            member_denied.update(deny_set)
            member_allowed.update(allow_set)
    # Discord-style resolution: role denies, role allows, then member-specific overrides.
    permission_alias = aliases.get(permission, permission)
    allowed = base_allowed
    if permission in everyone_denied or permission_alias in everyone_denied:
        allowed = False
    if permission in everyone_allowed or permission_alias in everyone_allowed:
        allowed = True
    if permission in role_denied or permission_alias in role_denied:
        allowed = False
    if permission in role_allowed or permission_alias in role_allowed:
        allowed = True
    if permission in member_denied or permission_alias in member_denied:
        allowed = False
    if permission in member_allowed or permission_alias in member_allowed:
        allowed = True
    return allowed


class ProfileInput(BaseModel):
    username: str = Field(min_length=2, max_length=40)
    bio: str = Field(default="", max_length=500)
    status: str = Field(default="online", pattern="^(online|away|dnd|invisible)$")
    theme: str = Field(default="system", pattern="^(system|light|dark)$")
    pronouns: str = Field(default="", max_length=40)


class FriendInput(BaseModel):
    handle: str = Field(min_length=3, max_length=32)


class MessageInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class InviteInput(BaseModel):
    max_uses: int | None = Field(default=None, ge=1, le=1000)
    expires_hours: int | None = Field(default=168, ge=1, le=8760)


class PermissionInput(BaseModel):
    role: str = Field(pattern="^(member|moderator|guest)$")
    permission: str = Field(pattern="^(view_channels|read_messages|send_messages|upload_files|manage_messages|manage_channels|manage_roles|invite_members|kick_members|join_voice|manage_voice)$")
    allowed: bool


class VoiceRoomInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)


@router.get("/profiles/{handle}")
def get_profile(handle: str, user: User = VERIFIED, db: Session = DB):
    target = db.scalar(select(User).where(User.handle == handle.lower()))
    if target is None:
        raise HTTPException(status_code=404, detail="Profil introuvable.")
    profile = db.get(UserProfile, target.id)
    from agora_api.features import ProfileAppearance
    appearance = db.get(ProfileAppearance, target.id)
    return {"id": str(target.id), "username": target.username, "handle": target.handle,
            "account_type": target.account_type, "bio": profile.bio if profile else "",
            "avatar_url": f"/api/v1/profiles/{target.handle}/assets/avatar" if profile and profile.avatar_key else None,
            "banner_url": f"/api/v1/profiles/{target.handle}/assets/banner" if profile and profile.banner_key else None,
            "status": profile.status if profile else "online", "theme": profile.theme if profile else "system",
            "pronouns": profile.pronouns if profile else "", "animated_avatar_url": f"/api/v1/features/profiles/{target.handle}/animated-assets/avatar" if appearance and appearance.avatar_gif_key else None, "animated_banner_url": f"/api/v1/features/profiles/{target.handle}/animated-assets/banner" if appearance and appearance.banner_gif_key else None, "accent_color": appearance.accent_color if appearance else "#8275d8", "background_color": appearance.background_color if appearance else "#17171c", "text_color": appearance.text_color if appearance else "#ececf0", "is_self": target.id == user.id}



@router.get("/profiles/{handle}/public")
def get_public_profile(handle: str, user: User = VERIFIED, db: Session = DB):
    target = db.scalar(select(User).where(User.handle == handle.lower(), User.verification_status == "verified"))
    if target is None:
        raise HTTPException(status_code=404, detail="Profil introuvable.")
    profile = db.get(UserProfile, target.id)
    badges = db.scalars(
        select(UserBadge).where(UserBadge.user_id == target.id).order_by(UserBadge.created_at.desc()).limit(20)
    ).all()
    platform_roles = db.scalars(
        select(PlatformRole).where(PlatformRole.user_id == target.id).order_by(PlatformRole.created_at.asc())
    ).all()
    role_labels = {
        "founder": "Fondateur AGORA",
        "admin": "Administrateur AGORA",
        "moderator": "Modérateur AGORA",
        "teacher": "Professeur",
        "cpe": "CPE",
        "school_admin": "Direction",
        "school_staff": "Personnel scolaire",
        "parent": "Parent",
    }
    role_badges = [
        {
            "key": role.role,
            "label": role_labels[role.role],
            "reason": "Rôle officiel de la plateforme",
            "awarded_at": role.created_at.isoformat() if role.created_at else None,
            "kind": "platform",
        }
        for role in platform_roles
        if role.role in role_labels
    ]
    account_badges = {
        "student": ("student", "Élève", "Compte élève vérifié"),
        "teacher": ("teacher", "Professeur", "Compte du personnel éducatif"),
        "admin": ("school_admin", "Personnel administratif", "Compte administratif"),
    }
    account_badge = account_badges.get(target.account_type)
    if account_badge:
        key, label, reason = account_badge
        role_badges.append({
            "key": key,
            "label": label,
            "reason": reason,
            "awarded_at": target.created_at.isoformat() if target.created_at else None,
            "kind": "account",
        })
    role_badges.sort(key=lambda badge: ROLE_BADGE_PRIORITY.get(badge["key"], 90))
    message_count = db.scalar(select(func.count()).select_from(Message).where(Message.author_user_id == target.id)) or 0
    topic_count = db.scalar(select(func.count()).select_from(ForumTopic).where(ForumTopic.author_id == target.id)) or 0
    reply_count = db.scalar(select(func.count()).select_from(ForumReply).where(ForumReply.author_id == target.id)) or 0
    server_count = db.scalar(select(func.count()).select_from(ServerMember).where(ServerMember.user_id == target.id)) or 0
    return {
        "id": str(target.id), "username": target.username, "handle": target.handle,
        "account_type": target.account_type, "bio": profile.bio if profile else "",
        "pronouns": profile.pronouns if profile else "",
        "avatar_url": f"/api/v1/profiles/{target.handle}/assets/avatar" if profile and profile.avatar_key else None,
        "banner_url": f"/api/v1/profiles/{target.handle}/assets/banner" if profile and profile.banner_key else None,
        "created_at": target.created_at.isoformat() if target.created_at else None,
        "is_self": target.id == user.id,
        "role_badges": role_badges,
        "badges": [{"key": badge.badge_key, "reason": badge.reason, "awarded_at": badge.created_at.isoformat()} for badge in badges],
        "stats": {"messages": message_count, "forum_topics": topic_count, "forum_replies": reply_count, "servers": server_count},
    }


@router.put("/profiles/me")
def update_profile(payload: ProfileInput, user: User = VERIFIED, db: Session = DB):
    user.username = payload.username.strip()
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    profile.bio, profile.status, profile.theme, profile.pronouns = payload.bio.strip(), payload.status, payload.theme, payload.pronouns.strip()
    profile.updated_at = datetime.now(UTC)
    db.commit()
    return {"updated": True}






@router.get("/profiles/{handle}/assets/{kind}")
def get_profile_asset(handle: str, kind: str, db: Session = DB):
    target = db.scalar(select(User).where(User.handle == handle.lower()))
    if target is None or kind not in {"avatar", "banner"}:
        raise HTTPException(status_code=404, detail="Image de profil introuvable.")
    profile = db.get(UserProfile, target.id)
    key = profile.avatar_key if profile and kind == "avatar" else profile.banner_key if profile else None
    if not key:
        raise HTTPException(status_code=404, detail="Image de profil introuvable.")
    try:
        attachment = db.get(Attachment, UUID(key))
    except ValueError:
        attachment = None
    if attachment is None:
        raise HTTPException(status_code=404, detail="Image indisponible.")
    path = settings.attachment_dir / attachment.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image indisponible.")
    return FileResponse(path, media_type=attachment.mime_type, headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"})


@router.get("/voice/ice-config")
def voice_ice_config(user: User = VERIFIED):
    import json
    try:
        servers = json.loads(settings.ice_servers_json)
        if not isinstance(servers, list):
            raise TypeError
    except (ValueError, TypeError):
        raise HTTPException(status_code=503, detail="Configuration ICE invalide.") from None
    return {"ice_servers": servers}

@router.post("/profiles/me/assets", status_code=201)
async def upload_profile_asset(kind: str, file: UploadFile = File(...),  # noqa: B008
                               user: User = VERIFIED, db: Session = DB):
    if kind not in {"avatar", "banner"}:
        raise HTTPException(status_code=422, detail="Type d'image invalide.")
    data = await file.read(5 * 1024 * 1024 + 1)
    if not data or len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image vide ou supérieure à 5 Mo.")
    mime = file.content_type or ""
    try:
        if mime not in {"image/png", "image/jpeg", "image/webp"}:
            raise FileValidationError("Format non autorisé.")
        validate_image(data, mime)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=415,
            detail="Image invalide. Seules les images PNG, JPEG et WebP valides sont autorisées.",
        ) from exc
    key = secrets.token_hex(24)
    settings.attachment_dir.mkdir(parents=True, exist_ok=True)
    store_private_file(settings.attachment_dir, key, data)
    item = Attachment(id=uuid4(), uploader_id=user.id, filename=Path(file.filename or kind).name[:255],
        storage_key=key, mime_type=mime, byte_size=len(data), sha256=hashlib.sha256(data).hexdigest())
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    db.add(item)
    try:
        db.flush()
        if kind == "avatar":
            profile.avatar_key = str(item.id)
        else:
            profile.banner_key = str(item.id)
        db.commit()
    except Exception:
        db.rollback()
        (settings.attachment_dir / key).unlink(missing_ok=True)
        raise
    return {"id": str(item.id), "url": f"/api/v1/files/{item.id}"}

@router.post("/friends/requests", status_code=201)
def send_friend_request(payload: FriendInput, user: User = VERIFIED, db: Session = DB):
    target = db.scalar(select(User).where(User.handle == payload.handle.lower()))
    if target is None or target.id == user.id or target.verification_status != "verified":
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    pair = db.scalar(select(FriendRequest).where(
        or_(and_(FriendRequest.sender_id == user.id, FriendRequest.recipient_id == target.id),
            and_(FriendRequest.sender_id == target.id, FriendRequest.recipient_id == user.id))))
    if pair and pair.status == "blocked":
        raise HTTPException(status_code=403, detail="Cette relation est bloquée.")
    if pair and pair.status == "accepted":
        raise HTTPException(status_code=409, detail="Vous êtes déjà amis.")
    if pair and pair.status == "pending":
        if pair.sender_id == target.id:
            pair.status = "accepted"
            notify(db, target.id, "friend_accepted", "Demande acceptée", f"{user.username} a accepté ta demande.")
            db.commit()
            return {"status": "accepted"}
        raise HTTPException(status_code=409, detail="Demande déjà envoyée.")
    if pair:
        pair.sender_id, pair.recipient_id, pair.status = user.id, target.id, "pending"
        pair.updated_at = datetime.now(UTC)
    else:
        db.add(FriendRequest(id=uuid4(), sender_id=user.id, recipient_id=target.id, status="pending"))
    notify(db, target.id, "friend_request", "Nouvelle demande d'ami", f"{user.username} souhaite t'ajouter.", {"handle": user.handle})
    db.commit()
    return {"status": "pending"}




@router.post("/friends/{friend_id}/block")
def block_friend(friend_id: UUID, user: User = VERIFIED, db: Session = DB):
    if friend_id == user.id or db.get(User, friend_id) is None:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    pair = db.scalar(select(FriendRequest).where(
        or_(and_(FriendRequest.sender_id == user.id, FriendRequest.recipient_id == friend_id),
            and_(FriendRequest.sender_id == friend_id, FriendRequest.recipient_id == user.id))))
    if pair is None:
        db.add(FriendRequest(id=uuid4(), sender_id=user.id, recipient_id=friend_id, status="blocked"))
    else:
        pair.sender_id, pair.recipient_id, pair.status = user.id, friend_id, "blocked"
        pair.updated_at = datetime.now(UTC)
    db.commit()
    return {"blocked": True}


@router.delete("/friends/{friend_id}/block")
def unblock_friend(friend_id: UUID, user: User = VERIFIED, db: Session = DB):
    pair = db.scalar(select(FriendRequest).where(
        FriendRequest.sender_id == user.id, FriendRequest.recipient_id == friend_id,
        FriendRequest.status == "blocked"))
    if pair is None:
        raise HTTPException(status_code=404, detail="Blocage introuvable.")
    db.delete(pair)
    db.commit()
    return {"blocked": False}

@router.get("/friends")
def list_friends(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(FriendRequest).where(
        FriendRequest.status == "accepted",
        or_(FriendRequest.sender_id == user.id, FriendRequest.recipient_id == user.id))).all()
    result = []
    for row in rows:
        other_id = row.recipient_id if row.sender_id == user.id else row.sender_id
        other = db.get(User, other_id)
        if other:
            result.append({"id": str(other.id), "username": other.username, "handle": other.handle})
    return result


@router.get("/friends/requests")
def incoming_friend_requests(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(FriendRequest).where(FriendRequest.recipient_id == user.id, FriendRequest.status == "pending")).all()
    return [{"id": str(r.id), "handle": db.get(User, r.sender_id).handle} for r in rows]


@router.post("/friends/requests/{request_id}/{decision}")
def decide_friend_request(request_id: UUID, decision: str, user: User = VERIFIED, db: Session = DB):
    if decision not in {"accept", "reject"}:
        raise HTTPException(status_code=422, detail="Décision invalide.")
    item = db.get(FriendRequest, request_id)
    if item is None or item.recipient_id != user.id or item.status != "pending":
        raise HTTPException(status_code=404, detail="Demande introuvable.")
    item.status = "accepted" if decision == "accept" else "rejected"
    item.updated_at = datetime.now(UTC)
    if decision == "accept":
        notify(db, item.sender_id, "friend_accepted", "Demande acceptée", f"{user.username} a accepté ta demande.")
    db.commit()
    return {"status": item.status}


@router.delete("/friends/{friend_id}")
def remove_friend(friend_id: UUID, user: User = VERIFIED, db: Session = DB):
    item = db.scalar(select(FriendRequest).where(
        FriendRequest.status == "accepted",
        or_(and_(FriendRequest.sender_id == user.id, FriendRequest.recipient_id == friend_id),
            and_(FriendRequest.sender_id == friend_id, FriendRequest.recipient_id == user.id))))
    if item is None:
        raise HTTPException(status_code=404, detail="Amitié introuvable.")
    db.delete(item)
    db.commit()
    return {"removed": True}


def get_or_create_conversation(a: UUID, b: UUID, db: Session) -> DirectConversation:
    low, high = sorted((a, b), key=str)
    item = db.scalar(select(DirectConversation).where(
        DirectConversation.user_low_id == low, DirectConversation.user_high_id == high))
    if item is None:
        item = DirectConversation(id=uuid4(), user_low_id=low, user_high_id=high)
        db.add(item)
        db.flush()
    return item


def are_friends(a: UUID, b: UUID, db: Session) -> bool:
    return db.scalar(select(FriendRequest.id).where(FriendRequest.status == "accepted",
        or_(and_(FriendRequest.sender_id == a, FriendRequest.recipient_id == b),
            and_(FriendRequest.sender_id == b, FriendRequest.recipient_id == a)))) is not None


@router.get("/dm")
def list_dm_conversations(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(DirectConversation).where(
        or_(DirectConversation.user_low_id == user.id, DirectConversation.user_high_id == user.id))).all()
    return [{"id": str(r.id), "other_user_id": str(r.user_high_id if r.user_low_id == user.id else r.user_low_id)} for r in rows]


@router.get("/dm/{other_user_id}/messages")
def get_dm(other_user_id: UUID, user: User = VERIFIED, db: Session = DB):
    if not are_friends(user.id, other_user_id, db):
        raise HTTPException(status_code=403, detail="Les messages privés sont réservés aux amis.")
    conversation = get_or_create_conversation(user.id, other_user_id, db)
    rows = db.scalars(select(DirectMessage).where(DirectMessage.conversation_id == conversation.id)
                      .order_by(DirectMessage.created_at.asc()).limit(300)).all()
    return [{"id": str(m.id), "sender_id": str(m.sender_id), "content": m.content, "created_at": m.created_at.isoformat(),
             "attachments": [{"id": str(a.id), "filename": a.filename, "url": f"/api/v1/files/{a.id}"} for a in db.scalars(select(Attachment).where(Attachment.direct_message_id == m.id)).all()]}
            for m in rows]


@router.post("/dm/{other_user_id}/messages", status_code=201)
def send_dm(other_user_id: UUID, payload: MessageInput, user: User = VERIFIED, db: Session = DB):
    if not are_friends(user.id, other_user_id, db):
        raise HTTPException(status_code=403, detail="Les messages privés sont réservés aux amis.")
    conversation = get_or_create_conversation(user.id, other_user_id, db)
    message = DirectMessage(id=uuid4(), conversation_id=conversation.id, sender_id=user.id, content=payload.content.strip())
    db.add(message)
    notify(db, other_user_id, "direct_message", "Nouveau message privé", f"{user.username} t'a envoyé un message.")
    db.commit()
    return {"id": str(message.id), "created_at": message.created_at.isoformat()}




@router.get("/servers/{server_id}/members")
def list_server_members(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    member_role(server_id, user.id, db)
    rows = db.scalars(select(ServerMember).where(ServerMember.server_id == server_id)).all()
    people = {person.id: person for person in db.scalars(
        select(User).where(User.id.in_([row.user_id for row in rows]))
    ).all()} if rows else {}
    platform_role_rows = db.scalars(
        select(PlatformRole).where(PlatformRole.user_id.in_(list(people)))
    ).all() if people else []
    roles_by_user: dict[UUID, list[str]] = {}
    for platform_role in platform_role_rows:
        roles_by_user.setdefault(platform_role.user_id, []).append(platform_role.role)
    result = []
    for row in rows:
        person = people.get(row.user_id)
        if person:
            custom_role_ids = db.scalars(select(ServerMemberRole.role_id).where(
                ServerMemberRole.server_id == server_id, ServerMemberRole.user_id == person.id,
            )).all()
            result.append({"id": str(person.id), "username": person.username, "handle": person.handle,
                           "role": row.role, "role_ids": [str(role_id) for role_id in custom_role_ids],
                           "account_type": person.account_type,
                           "role_badges": sorted(
                               roles_by_user.get(person.id, []) + [person.account_type],
                               key=lambda role: ROLE_BADGE_PRIORITY.get(role, 90),
                           )})
    can_manage_roles = member_role(server_id, user.id, db) == "owner"
    return [{**item, "can_manage_roles": can_manage_roles} for item in result]


@router.put("/servers/{server_id}/members/{member_id}/role")
def set_server_member_role(server_id: UUID, member_id: UUID, role: str, user: User = VERIFIED, db: Session = DB):
    if role not in {"member", "moderator", "guest", "admin"}:
        raise HTTPException(status_code=422, detail="Rôle invalide.")
    if member_role(server_id, user.id, db) != "owner":
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut gérer les rôles.")
    target = db.get(ServerMember, (server_id, member_id))
    if target is None or target.role == "owner":
        raise HTTPException(status_code=404, detail="Membre introuvable ou protégé.")
    target.role = role
    db.commit()
    return {"user_id": str(member_id), "role": role}


@router.delete("/servers/{server_id}/members/{member_id}")
def kick_server_member(server_id: UUID, member_id: UUID, user: User = VERIFIED, db: Session = DB):
    if not can(server_id, user.id, "kick_members", db):
        raise HTTPException(status_code=403, detail="Permission d'expulsion manquante.")
    target = db.get(ServerMember, (server_id, member_id))
    if target is None or target.role == "owner":
        raise HTTPException(status_code=404, detail="Membre introuvable ou protégé.")
    help_setting = db.get(PlatformSetting, "official_help_server_id")
    if help_setting is not None and help_setting.value == str(server_id):
        actor_roles = platform_roles(user.id, db)
        if "founder" not in actor_roles:
            raise HTTPException(status_code=403, detail="Le serveur d'aide officiel est obligatoire : seul un fondateur peut retirer un membre.")
    db.delete(target)
    db.commit()
    return {"removed": True}

@router.post("/servers/{server_id}/invites", status_code=201)
def create_invite(server_id: UUID, payload: InviteInput, user: User = VERIFIED, db: Session = DB):
    if not can(server_id, user.id, "invite_members", db):
        raise HTTPException(status_code=403, detail="Permission d'invitation manquante.")
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(hours=payload.expires_hours) if payload.expires_hours else None
    invite = ServerInvite(id=uuid4(), server_id=server_id, creator_id=user.id,
                          token_hash=hashlib.sha256(token.encode()).hexdigest(),
                          max_uses=payload.max_uses, expires_at=expires)
    db.add(invite)
    db.commit()
    return {"code": token, "url": f"{settings.public_web_url}/invite/{token}", "expires_at": expires.isoformat() if expires else None}


@router.post("/invites/{code}/accept")
def accept_invite(code: str, user: User = VERIFIED, db: Session = DB):
    digest = hashlib.sha256(code.encode()).hexdigest()
    invite = db.scalar(select(ServerInvite).where(ServerInvite.token_hash == digest))
    now = datetime.now(UTC)
    expiry = invite.expires_at if invite is not None else None
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=UTC)
    if invite is None or (expiry and expiry <= now) or (invite.max_uses is not None and invite.uses >= invite.max_uses):
        raise HTTPException(status_code=404, detail="Invitation invalide ou expirée.")
    if db.get(ServerMember, (invite.server_id, user.id)) is None:
        db.add(ServerMember(server_id=invite.server_id, user_id=user.id, role="member"))
        invite.uses += 1
    db.commit()
    return {"server_id": str(invite.server_id), "joined": True}


@router.get("/servers/{server_id}/permissions")
def list_permissions(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    member_role(server_id, user.id, db)
    rows = db.scalars(select(ServerPermission).where(ServerPermission.server_id == server_id)).all()
    return [{"role": r.role, "permission": r.permission, "allowed": r.allowed} for r in rows]


@router.put("/servers/{server_id}/permissions")
def set_permission(server_id: UUID, payload: PermissionInput, user: User = VERIFIED, db: Session = DB):
    role = member_role(server_id, user.id, db)
    if role != "owner":
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut modifier les permissions.")
    item = db.scalar(select(ServerPermission).where(ServerPermission.server_id == server_id,
        ServerPermission.role == payload.role, ServerPermission.permission == payload.permission))
    if item is None:
        item = ServerPermission(id=uuid4(), server_id=server_id, role=payload.role,
                                permission=payload.permission, allowed=payload.allowed)
        db.add(item)
    else:
        item.allowed = payload.allowed
    db.commit()
    return {"role": item.role, "permission": item.permission, "allowed": item.allowed}


@router.post("/servers/{server_id}/voice-rooms", status_code=201)
def create_voice_room(server_id: UUID, payload: VoiceRoomInput, user: User = VERIFIED, db: Session = DB):
    if not can(server_id, user.id, "manage_voice", db):
        raise HTTPException(status_code=403, detail="Permission de gestion vocale manquante.")
    room = VoiceRoom(id=uuid4(), server_id=server_id, name=payload.name.strip(), created_by=user.id)
    db.add(room)
    db.commit()
    return {"id": str(room.id), "server_id": str(server_id), "name": room.name}


@router.get("/servers/{server_id}/voice-rooms")
def list_voice_rooms(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if not can(server_id, user.id, "join_voice", db):
        raise HTTPException(status_code=403, detail="Permission vocale manquante.")
    rows = db.scalars(select(VoiceRoom).where(VoiceRoom.server_id == server_id)).all()
    return [{"id": str(r.id), "name": r.name} for r in rows]


@router.post("/files", status_code=201)
async def upload_file(file: UploadFile = File(...),  # noqa: B008
                      server_id: UUID | None = None,
                      message_id: UUID | None = None,
                      direct_message_id: UUID | None = None,
                      user: User = VERIFIED, db: Session = DB):
    if direct_message_id and (server_id or message_id):
        raise HTTPException(status_code=422, detail="Association de fichier invalide.")
    if server_id is None and direct_message_id is None:
        raise HTTPException(status_code=422, detail="Un fichier doit être associé à un serveur ou à une conversation privée.")
    if server_id and not can(server_id, user.id, "upload_files", db):
        raise HTTPException(status_code=403, detail="Permission d’envoi de fichiers manquante.")
    if message_id:
        message = db.get(Message, message_id)
        if (message is None or message.author_user_id != user.id or message.server_id != server_id
                or not can(server_id, user.id, "view_channels", db, message.channel_id, "text")
                or not can(server_id, user.id, "send_messages", db, message.channel_id, "text")
                or not can(server_id, user.id, "upload_files", db, message.channel_id, "text")):
            raise HTTPException(status_code=403, detail="Association au message refusée.")
    if direct_message_id:
        direct_message = db.get(DirectMessage, direct_message_id)
        conversation = db.get(DirectConversation, direct_message.conversation_id) if direct_message else None
        if (conversation is None
                or user.id not in {conversation.user_low_id, conversation.user_high_id}
                or direct_message.sender_id != user.id
                or not are_friends(conversation.user_low_id, conversation.user_high_id, db)):
            raise HTTPException(status_code=403, detail="Tu ne peux joindre un fichier qu'à ton propre message privé.")
    upload_limit = MAX_UPLOAD
    data = await file.read(upload_limit + 1)
    if not data or len(data) > upload_limit:
        limit_mb = upload_limit // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"Fichier vide ou supérieur à {limit_mb} Mo.")
    mime = file.content_type or "application/octet-stream"
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Type de fichier non autorisé.")
    try:
        if mime in {"image/png", "image/jpeg", "image/webp"}:
            validate_image(data, mime)
        elif mime == "image/gif":
            validate_image(data, mime, allow_animation=True)
            from agora_api.features import sanitize_animated_gif
            data = sanitize_animated_gif(data)
        elif mime == "application/pdf":
            validate_pdf(data)
        elif mime == "text/plain":
            validate_text(data)
        elif mime == "application/zip" or mime.startswith(
            "application/vnd.openxmlformats-officedocument."
        ):
            validate_zip(data, mime)
        else:
            raise FileValidationError("Type de fichier non autorisé.")
    except FileValidationError as exc:
        raise HTTPException(
            status_code=415,
            detail="Le contenu du fichier est invalide ou ne correspond pas à son type.",
        ) from exc
    key = secrets.token_hex(24)
    folder = settings.attachment_dir
    folder.mkdir(parents=True, exist_ok=True)
    store_private_file(folder, key, data)
    filename = Path(file.filename or "fichier").name[:255]
    item = Attachment(id=uuid4(), uploader_id=user.id, server_id=server_id, message_id=message_id, direct_message_id=direct_message_id, filename=filename,
                      storage_key=key, mime_type=mime, byte_size=len(data),
                      sha256=hashlib.sha256(data).hexdigest())
    db.add(item)
    try:
        db.commit()
    except Exception:
        db.rollback()
        (folder / key).unlink(missing_ok=True)
        raise
    return {"id": str(item.id), "filename": filename, "mime_type": mime, "byte_size": len(data),
            "url": f"/api/v1/files/{item.id}"}


@router.get("/files/{file_id}")
def download_file(file_id: UUID, user: User = VERIFIED, db: Session = DB):
    item = db.get(Attachment, file_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Fichier introuvable.")
    if item.server_id:
        if not can(item.server_id, user.id, "view_channels", db):
            raise HTTPException(status_code=403, detail="Accès au fichier refusé.")
        if item.message_id:
            message = db.get(Message, item.message_id)
            if message is None or message.deleted_at is not None or message.server_id != item.server_id:
                raise HTTPException(status_code=404, detail="Message ou fichier indisponible.")
            if not can(item.server_id, user.id, "view_channels", db, message.channel_id, "text") or not can(item.server_id, user.id, "read_messages", db, message.channel_id, "text"):
                raise HTTPException(status_code=403, detail="Permission de lecture manquante.")
        elif not can(item.server_id, user.id, "view_channels", db):
            raise HTTPException(status_code=403, detail="Accès au fichier refusé.")
    if item.direct_message_id:
        dm = db.get(DirectMessage, item.direct_message_id)
        conversation = db.get(DirectConversation, dm.conversation_id) if dm else None
        if conversation is None or user.id not in {conversation.user_low_id, conversation.user_high_id} or not are_friends(conversation.user_low_id, conversation.user_high_id, db):
            raise HTTPException(status_code=403, detail="Fichier privé.")
    elif item.uploader_id != user.id and item.server_id is None:
        raise HTTPException(status_code=403, detail="Fichier privé.")
    path = settings.attachment_dir / item.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Fichier indisponible.")
    return FileResponse(path, media_type=item.mime_type, filename=item.filename,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/notifications")
def get_notifications(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(AppNotification).where(AppNotification.recipient_id == user.id)
                      .order_by(AppNotification.created_at.desc()).limit(100)).all()
    return [{"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body,
             "payload": json.loads(n.payload), "read": n.read_at is not None,
             "created_at": n.created_at.isoformat()} for n in rows]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: UUID, user: User = VERIFIED, db: Session = DB):
    item = db.get(AppNotification, notification_id)
    if item is None or item.recipient_id != user.id:
        raise HTTPException(status_code=404, detail="Notification introuvable.")
    item.read_at = datetime.now(UTC)
    db.commit()
    return {"read": True}
