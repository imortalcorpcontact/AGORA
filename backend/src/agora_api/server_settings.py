# ruff: noqa: I001
from __future__ import annotations

import json
import re
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.auth import require_verified
from agora_api.database import get_db
from agora_api.models import (
    PlatformAuditEvent, Server, ServerChannel, ServerChannelCategory, ServerChannelConfig,
    ServerChannelPermission, ServerMember, ServerMemberRole, ServerRole,
    User, VoiceRoom,
)
from agora_api.social import can

router = APIRouter(tags=["server-roles", "server-channel-settings"])
DB = Depends(get_db)
VERIFIED = Depends(require_verified)

PERMISSIONS = {
    "administrator", "view_channels", "manage_channels", "manage_roles",
    "manage_server", "create_invite", "kick_members", "ban_members",
    "manage_messages", "view_audit_log", "send_messages", "send_tts",
    "manage_messages_threads", "embed_links", "attach_files", "read_history",
    "mention_everyone", "mention_roles", "use_external_emoji", "use_external_stickers",
    "add_reactions", "connect", "speak", "video", "stream", "mute_members",
    "deafen_members", "move_members", "manage_voice", "manage_webhooks",
    "view_members", "change_nickname", "manage_nicknames", "manage_member_roles",
    "create_public_threads", "create_private_threads", "send_messages_in_threads",
    "use_application_commands", "view_events", "create_events", "manage_events",
    "manage_emojis_and_stickers", "create_expressions",
}


def audit_server_action(db: Session, actor: User, server_id: UUID, event: str,
                        target_user_id: UUID | None = None, details: dict | None = None) -> None:
    db.add(PlatformAuditEvent(
        actor_user_id=actor.id, target_user_id=target_user_id, event_type=event,
        reason="Action de gestion du serveur",
        details=json.dumps({"server_id": str(server_id), **(details or {})}, ensure_ascii=False)[:3000],
    ))


def require_owner(server_id: UUID, user: User, db: Session, permission: str = "manage_roles") -> None:
    if db.get(Server, server_id) is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    if permission == "manage_roles":
        membership = db.get(ServerMember, (server_id, user.id))
        if membership is None or membership.role != "owner":
            raise HTTPException(status_code=403, detail="Seul le propriétaire peut modifier la hiérarchie des rôles.")
    elif not can(server_id, user.id, permission, db):
        raise HTTPException(status_code=403, detail="Permission insuffisante.")


def role_manager_top(server_id: UUID, user: User, db: Session) -> int:
    membership = db.get(ServerMember, (server_id, user.id))
    if membership is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres.")
    if membership.role == "owner":
        return 10000
    if not can(server_id, user.id, "manage_roles", db):
        raise HTTPException(status_code=403, detail="Permission de gestion des rôles manquante.")
    assigned_ids = db.scalars(select(ServerMemberRole.role_id).where(
        ServerMemberRole.server_id == server_id, ServerMemberRole.user_id == user.id,
    )).all()
    top = db.scalar(select(ServerRole.position).where(
        ServerRole.server_id == server_id, ServerRole.id.in_(assigned_ids),
    ).order_by(ServerRole.position.desc()).limit(1)) if assigned_ids else None
    if top is None:
        raise HTTPException(status_code=403, detail="Aucun rôle hiérarchique ne permet cette action.")
    return top


def ensure_assignable_permissions(server_id: UUID, user: User, db: Session, requested: list[str]) -> None:
    membership = db.get(ServerMember, (server_id, user.id))
    if membership is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    # The full administrator capability bypasses all channel overrides and role
    # hierarchy checks. It must therefore remain exclusive to the server owner.
    if "administrator" in requested and membership.role != "owner":
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut attribuer la permission Administrateur.")
    if membership.role == "owner":
        return
    assigned_ids = db.scalars(select(ServerMemberRole.role_id).where(
        ServerMemberRole.server_id == server_id, ServerMemberRole.user_id == user.id,
    )).all()
    rows = db.scalars(select(ServerRole).where(ServerRole.server_id == server_id, ServerRole.id.in_(assigned_ids))).all() if assigned_ids else []
    own = set()
    for row in rows:
        own.update(parse_permission_list(row.permissions))
    if not set(requested).issubset(own):
        raise HTTPException(status_code=403, detail="Tu ne peux pas attribuer des permissions supérieures aux tiennes.")


def parse_permission_list(raw: str | None) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(value, list):
        return []
    return [permission for permission in value if isinstance(permission, str) and permission in PERMISSIONS]


def serialize_role(role: ServerRole) -> dict:
    return {"id": str(role.id), "name": role.name, "color": role.color,
            "position": role.position, "permissions": parse_permission_list(role.permissions),
            "mentionable": role.mentionable, "hoist": role.hoist}


class RoleInput(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    color: str = Field(default="#99aab5", pattern="^#[0-9a-fA-F]{6}$")
    position: int = Field(default=0, ge=0, le=250)
    permissions: list[str] = Field(default_factory=list, max_length=60)
    mentionable: bool = False
    hoist: bool = False


class AssignmentInput(BaseModel):
    role_ids: list[UUID] = Field(max_length=30)


class CategoryInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    position: int = Field(default=0, ge=0, le=500)


class ChannelConfigInput(BaseModel):
    channel_type: str = Field(pattern="^(text|voice)$")
    category_id: UUID | None = None
    position: int = Field(default=0, ge=0, le=1000)
    topic: str = Field(default="", max_length=1024)


class OverwriteInput(BaseModel):
    channel_type: str = Field(pattern="^(text|voice)$")
    target_type: str = Field(pattern="^(role|member|everyone)$")
    target_id: UUID
    allow_permissions: list[str] = Field(default_factory=list, max_length=60)
    deny_permissions: list[str] = Field(default_factory=list, max_length=60)



class ChannelRenameInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    channel_type: str = Field(pattern="^(text|voice)$")


@router.put("/servers/{server_id}/channels/{channel_id}/rename")
def rename_channel(server_id: UUID, channel_id: UUID, payload: ChannelRenameInput, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    channel = db.get(ServerChannel, channel_id) if payload.channel_type == "text" else db.get(VoiceRoom, channel_id)
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    channel.name = re.sub(r"[^a-z0-9-]", "-", payload.name.strip().lower()).strip("-")[:80]
    if len(channel.name) < 2:
        raise HTTPException(status_code=422, detail="Nom de salon invalide.")
    audit_server_action(db, user, server_id, "server_channel_renamed", details={"channel_id": str(channel_id), "name": channel.name, "type": payload.channel_type})
    db.commit()
    return {"id": str(channel.id), "name": channel.name, "type": payload.channel_type}


@router.delete("/servers/{server_id}/channels/{channel_id}")
def delete_channel(server_id: UUID, channel_id: UUID, channel_type: str, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    channel = db.get(ServerChannel, channel_id) if channel_type == "text" else db.get(VoiceRoom, channel_id) if channel_type == "voice" else None
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    for config in db.scalars(select(ServerChannelConfig).where(
        ServerChannelConfig.server_id == server_id, ServerChannelConfig.channel_id == channel_id,
    )).all():
        db.delete(config)
    for override in db.scalars(select(ServerChannelPermission).where(
        ServerChannelPermission.server_id == server_id, ServerChannelPermission.channel_id == channel_id,
    )).all():
        db.delete(override)
    db.delete(channel)
    audit_server_action(db, user, server_id, "server_channel_deleted", details={"channel_id": str(channel_id), "type": channel_type})
    db.commit()
    return {"deleted": True}

@router.get("/servers/{server_id}/roles")
def list_roles(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres.")
    return [serialize_role(r) for r in db.scalars(
        select(ServerRole).where(ServerRole.server_id == server_id).order_by(ServerRole.position.desc(), ServerRole.created_at.asc())
    ).all()]


@router.post("/servers/{server_id}/roles", status_code=201)
def create_role(server_id: UUID, payload: RoleInput, user: User = VERIFIED, db: Session = DB):
    top = role_manager_top(server_id, user, db)
    if payload.position >= top:
        raise HTTPException(status_code=403, detail="Un rôle ne peut pas être placé au-dessus de ton rôle le plus élevé.")
    ensure_assignable_permissions(server_id, user, db, payload.permissions)
    if any(p not in PERMISSIONS for p in payload.permissions):
        raise HTTPException(status_code=422, detail="Permission inconnue.")
    if db.scalar(select(ServerRole.id).where(ServerRole.server_id == server_id, ServerRole.name == payload.name.strip())):
        raise HTTPException(status_code=409, detail="Ce rôle existe déjà.")
    role = ServerRole(id=uuid4(), server_id=server_id, name=payload.name.strip(),
                      color=payload.color.lower(), position=payload.position,
                      permissions=json.dumps(sorted(set(payload.permissions))),
                      mentionable=payload.mentionable, hoist=payload.hoist)
    db.add(role)
    audit_server_action(db, user, server_id, "server_role_created", details={"role_id": str(role.id), "role_name": role.name})
    db.commit()
    return serialize_role(role)


@router.put("/servers/{server_id}/roles/{role_id}")
def update_role(server_id: UUID, role_id: UUID, payload: RoleInput, user: User = VERIFIED, db: Session = DB):
    top = role_manager_top(server_id, user, db)
    role = db.get(ServerRole, role_id)
    if role is None or role.server_id != server_id:
        raise HTTPException(status_code=404, detail="Rôle introuvable.")
    if role.position >= top or payload.position >= top:
        raise HTTPException(status_code=403, detail="Tu ne peux modifier que les rôles situés sous le tien.")
    ensure_assignable_permissions(server_id, user, db, payload.permissions)
    if any(p not in PERMISSIONS for p in payload.permissions):
        raise HTTPException(status_code=422, detail="Permission inconnue.")
    duplicate = db.scalar(select(ServerRole.id).where(ServerRole.server_id == server_id, ServerRole.name == payload.name.strip(), ServerRole.id != role_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="Ce nom est déjà utilisé.")
    role.name, role.color, role.position = payload.name.strip(), payload.color.lower(), payload.position
    role.permissions = json.dumps(sorted(set(payload.permissions)))
    role.mentionable, role.hoist = payload.mentionable, payload.hoist
    audit_server_action(db, user, server_id, "server_role_updated", details={"role_id": str(role.id), "role_name": role.name})
    db.commit()
    return serialize_role(role)


@router.delete("/servers/{server_id}/roles/{role_id}")
def delete_role(server_id: UUID, role_id: UUID, user: User = VERIFIED, db: Session = DB):
    top = role_manager_top(server_id, user, db)
    role = db.get(ServerRole, role_id)
    if role is None or role.server_id != server_id:
        raise HTTPException(status_code=404, detail="Rôle introuvable.")
    if role.position >= top:
        raise HTTPException(status_code=403, detail="Tu ne peux supprimer que les rôles situés sous le tien.")
    for override in db.scalars(select(ServerChannelPermission).where(
        ServerChannelPermission.server_id == server_id, ServerChannelPermission.target_type == "role",
        ServerChannelPermission.target_id == role_id,
    )).all():
        db.delete(override)
    db.delete(role)
    audit_server_action(db, user, server_id, "server_role_deleted", details={"role_id": str(role_id), "role_name": role.name})
    db.commit()
    return {"deleted": True}


@router.put("/servers/{server_id}/members/{member_id}/roles")
def assign_roles(server_id: UUID, member_id: UUID, payload: AssignmentInput, user: User = VERIFIED, db: Session = DB):
    top = role_manager_top(server_id, user, db)
    member = db.get(ServerMember, (server_id, member_id))
    if member is None or member.role == "owner":
        raise HTTPException(status_code=404, detail="Membre introuvable ou protégé.")
    current_ids = db.scalars(select(ServerMemberRole.role_id).where(ServerMemberRole.server_id == server_id, ServerMemberRole.user_id == member_id)).all()
    current_top = db.scalar(select(ServerRole.position).where(ServerRole.id.in_(current_ids)).order_by(ServerRole.position.desc()).limit(1)) if current_ids else -1
    if current_top is not None and current_top >= top:
        raise HTTPException(status_code=403, detail="Tu ne peux modifier les rôles d'un membre de rang égal ou supérieur.")
    roles = db.scalars(select(ServerRole).where(ServerRole.server_id == server_id, ServerRole.id.in_(payload.role_ids))).all() if payload.role_ids else []
    if len(roles) != len(set(payload.role_ids)):
        raise HTTPException(status_code=422, detail="Un ou plusieurs rôles ne sont pas dans ce serveur.")
    if any(role.position >= top for role in roles):
        raise HTTPException(status_code=403, detail="Tu ne peux attribuer que des rôles situés sous le tien.")
    # Treat malformed or legacy permission JSON as an empty permission set;
    # never let corrupted database content crash role assignment or grant rights.
    ensure_assignable_permissions(
        server_id, user, db,
        [permission for role in roles for permission in parse_permission_list(role.permissions)],
    )
    db.query(ServerMemberRole).filter_by(server_id=server_id, user_id=member_id).delete(synchronize_session=False)
    for role in roles:
        db.add(ServerMemberRole(server_id=server_id, user_id=member_id, role_id=role.id))
    audit_server_action(db, user, server_id, "server_member_roles_changed", target_user_id=member_id, details={"role_ids": [str(r.id) for r in roles]})
    db.commit()
    return {"user_id": str(member_id), "role_ids": [str(r.id) for r in roles]}


@router.get("/servers/{server_id}/channel-categories")
def list_categories(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres.")
    categories = db.scalars(select(ServerChannelCategory).where(ServerChannelCategory.server_id == server_id).order_by(ServerChannelCategory.position.asc())).all()
    configs = db.scalars(select(ServerChannelConfig).where(ServerChannelConfig.server_id == server_id)).all()
    by_id = {str(c.id): c.name for c in categories}
    return {"categories": [{"id": str(c.id), "name": c.name, "position": c.position} for c in categories],
            "channels": [{"id": str(c.channel_id), "type": c.channel_type, "category_id": str(c.category_id) if c.category_id else None,
                          "category_name": by_id.get(str(c.category_id)), "position": c.position, "topic": c.topic} for c in configs]}


@router.post("/servers/{server_id}/channel-categories", status_code=201)
def create_category(server_id: UUID, payload: CategoryInput, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    category = ServerChannelCategory(id=uuid4(), server_id=server_id, name=payload.name.strip(), position=payload.position)
    db.add(category)
    audit_server_action(db, user, server_id, "server_channel_category_created", details={"category_id": str(category.id), "name": category.name})
    db.commit()
    return {"id": str(category.id), "name": category.name, "position": category.position}


@router.put("/servers/{server_id}/channel-categories/{category_id}")
def update_category(server_id: UUID, category_id: UUID, payload: CategoryInput, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    category = db.get(ServerChannelCategory, category_id)
    if category is None or category.server_id != server_id:
        raise HTTPException(status_code=404, detail="Catégorie introuvable.")
    category.name, category.position = payload.name.strip(), payload.position
    audit_server_action(db, user, server_id, "server_channel_category_updated", details={"category_id": str(category.id), "name": category.name})
    db.commit()
    return {"id": str(category.id), "name": category.name, "position": category.position}


@router.delete("/servers/{server_id}/channel-categories/{category_id}")
def delete_category(server_id: UUID, category_id: UUID, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    category = db.get(ServerChannelCategory, category_id)
    if category is None or category.server_id != server_id:
        raise HTTPException(status_code=404, detail="Catégorie introuvable.")
    db.delete(category)
    audit_server_action(db, user, server_id, "server_channel_category_deleted", details={"category_id": str(category_id)})
    db.commit()
    return {"deleted": True}


@router.put("/servers/{server_id}/channels/{channel_id}/config")
def update_channel_config(server_id: UUID, channel_id: UUID, payload: ChannelConfigInput, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    channel = db.get(ServerChannel, channel_id) if payload.channel_type == "text" else db.get(VoiceRoom, channel_id)
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    if payload.category_id and db.scalar(select(ServerChannelCategory.id).where(ServerChannelCategory.id == payload.category_id, ServerChannelCategory.server_id == server_id)) is None:
        raise HTTPException(status_code=422, detail="Catégorie invalide.")
    config = db.scalar(select(ServerChannelConfig).where(ServerChannelConfig.server_id == server_id, ServerChannelConfig.channel_id == channel_id, ServerChannelConfig.channel_type == payload.channel_type))
    if config is None:
        config = ServerChannelConfig(id=uuid4(), server_id=server_id, channel_id=channel_id, channel_type=payload.channel_type)
        db.add(config)
    config.category_id, config.position, config.topic = payload.category_id, payload.position, payload.topic.strip()
    audit_server_action(db, user, server_id, "server_channel_config_updated", details={"channel_id": str(channel_id), "channel_type": payload.channel_type})
    db.commit()
    return {"updated": True}


@router.get("/servers/{server_id}/channels/{channel_id}/overrides")
def list_overrides(server_id: UUID, channel_id: UUID, channel_type: str, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    rows = db.scalars(select(ServerChannelPermission).where(ServerChannelPermission.server_id == server_id, ServerChannelPermission.channel_id == channel_id, ServerChannelPermission.channel_type == channel_type)).all()
    return [{"id": str(r.id), "target_type": r.target_type, "target_id": str(r.target_id),
             "allow_permissions": parse_permission_list(r.allow_permissions),
             "deny_permissions": parse_permission_list(r.deny_permissions)} for r in rows]


@router.put("/servers/{server_id}/channels/{channel_id}/overrides")
def save_override(server_id: UUID, channel_id: UUID, payload: OverwriteInput, user: User = VERIFIED, db: Session = DB):
    require_owner(server_id, user, db, "manage_channels")
    channel = db.get(ServerChannel, channel_id) if payload.channel_type == "text" else db.get(VoiceRoom, channel_id)
    if channel is None or channel.server_id != server_id:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    if payload.target_type == "role":
        target = db.get(ServerRole, payload.target_id)
        if target is None or target.server_id != server_id:
            raise HTTPException(status_code=422, detail="Rôle invalide.")
    elif payload.target_type == "member":
        target = db.get(ServerMember, (server_id, payload.target_id))
        if target is None:
            raise HTTPException(status_code=422, detail="Membre invalide.")
    elif payload.target_id != UUID(int=0):
        raise HTTPException(status_code=422, detail="Cible @everyone invalide.")
    allowed = set(payload.allow_permissions)
    denied = set(payload.deny_permissions)
    if allowed & denied or not (allowed | denied) <= PERMISSIONS:
        raise HTTPException(status_code=422, detail="Permissions invalides ou contradictoires.")
    row = db.scalar(select(ServerChannelPermission).where(
        ServerChannelPermission.server_id == server_id, ServerChannelPermission.channel_id == channel_id,
        ServerChannelPermission.channel_type == payload.channel_type, ServerChannelPermission.target_type == payload.target_type,
        ServerChannelPermission.target_id == payload.target_id))
    if row is None:
        row = ServerChannelPermission(id=uuid4(), server_id=server_id, channel_id=channel_id,
                                      channel_type=payload.channel_type, target_type=payload.target_type, target_id=payload.target_id)
        db.add(row)
    row.allow_permissions, row.deny_permissions = json.dumps(sorted(allowed)), json.dumps(sorted(denied))
    audit_server_action(db, user, server_id, "server_channel_overwrite_saved", details={"channel_id": str(channel_id), "target_type": payload.target_type, "target_id": str(payload.target_id)})
    db.commit()
    return {"saved": True}
