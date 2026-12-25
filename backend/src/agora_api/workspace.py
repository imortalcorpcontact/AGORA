from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff, require_verified
from agora_api.database import get_db
from agora_api.features import StudyResource
from agora_api.models import (
    Attachment,
    CalendarEvent,
    CommunityEvent,
    DeletedAccountRecord,
    EventRSVP,
    ForumReply,
    ForumTopic,
    IPBan,
    MembershipSnapshot,
    Message,
    MessageDraft,
    MessagePin,
    MessageReaction,
    MessageReply,
    MessageTrash,
    ModerationAction,
    ModerationAppeal,
    ModerationAuditLog,
    PlatformAuditEvent,
    PlatformRole,
    PlatformSetting,
    Report,
    SchoolCardEvidence,
    Server,
    ServerMember,
    SpamEvent,
    StudyGroup,
    StudyGroupMember,
    StudyGroupMembershipSnapshot,
    StudyQuiz,
    StudyTask,
    StudyTaskCompletion,
    TimetableEntry,
    User,
    UserBadge,
    UserProfile,
    UserSanction,
    UserSession,
    WorkspacePoll,
    WorkspacePollVote,
    utc_now,
)
from agora_api.settings import settings
from agora_api.social import can

router = APIRouter(prefix="/workspace", tags=["workspace"])
admin_router = APIRouter(prefix="/admin", tags=["administration"])
DB = Depends(get_db)
CURRENT = Depends(current_user)
VERIFIED = Depends(require_verified)


def _staff(user: User, db: Session, founder: bool = False) -> set[str]:
    roles = require_staff(user, db)
    if founder and "founder" not in roles:
        raise HTTPException(status_code=403, detail="Action réservée aux fondateurs.")
    return roles


def _audit(db: Session, actor: User, event: str, reason: str = "", target: UUID | None = None, details: dict | None = None):
    db.add(PlatformAuditEvent(actor_user_id=actor.id, target_user_id=target, event_type=event,
                              reason=reason[:1000], details=json.dumps(details or {}, ensure_ascii=False)[:3000]))


def _ip_secret() -> bytes:
    secret = settings.ip_ban_secret
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Le blocage IP est désactivé : configure AGORA_IP_BAN_SECRET (32 caractères minimum).")
    return secret.encode()


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else ""
    trusted = {x.strip() for x in settings.trusted_proxy_ips.split(",") if x.strip()}
    if peer in trusted:
        candidate = request.headers.get("x-real-ip", peer).strip()
    else:
        candidate = peer
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return ""


def ip_digest(value: str) -> str:
    return hmac.new(_ip_secret(), value.encode(), hashlib.sha256).hexdigest()


def assert_ip_allowed(request: Request, db: Session) -> None:
    if len(settings.ip_ban_secret) < 32:
        return
    address = client_ip(request)
    if not address:
        return
    digest = ip_digest(address)
    now = utc_now()
    banned = db.scalar(select(IPBan.id).where(
        IPBan.ip_hash == digest, IPBan.revoked_at.is_(None),
        (IPBan.expires_at.is_(None)) | (IPBan.expires_at > now),
    ))
    if banned:
        raise HTTPException(status_code=403, detail="Accès AGORA bloqué depuis cette adresse réseau.")


def expel_user(user: User, sanction: UserSanction, db: Session) -> int:
    memberships = db.scalars(select(ServerMember).where(ServerMember.user_id == user.id)).all()
    for member in memberships:
        db.add(MembershipSnapshot(sanction_id=sanction.id, server_id=member.server_id,
                                  user_id=member.user_id, role=member.role, joined_at=member.joined_at))
        db.delete(member)
    group_memberships = db.scalars(select(StudyGroupMember).where(StudyGroupMember.user_id == user.id)).all()
    for member in group_memberships:
        db.add(StudyGroupMembershipSnapshot(sanction_id=sanction.id, group_id=member.group_id,
                                             user_id=member.user_id, created_at=member.created_at))
        db.delete(member)
    now = utc_now()
    for session in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))).all():
        session.revoked_at = now
    return len(memberships) + len(group_memberships)


def restore_memberships(user_id: UUID, sanction: UserSanction, db: Session) -> int:
    now = utc_now()
    active_ban = db.scalar(select(UserSanction.id).where(
        UserSanction.target_user_id == user_id,
        UserSanction.id != sanction.id,
        UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
        UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    ))
    sanction_ids = select(UserSanction.id).where(
        UserSanction.target_user_id == user_id,
        UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
    )
    deleted = db.scalar(select(DeletedAccountRecord.id).where(DeletedAccountRecord.user_id == user_id))
    if active_ban is not None:
        return 0
    if deleted is not None:
        for snapshot in db.scalars(select(MembershipSnapshot).where(MembershipSnapshot.sanction_id.in_(sanction_ids))).all():
            db.delete(snapshot)
        for snapshot in db.scalars(select(StudyGroupMembershipSnapshot).where(StudyGroupMembershipSnapshot.sanction_id.in_(sanction_ids))).all():
            db.delete(snapshot)
        return 0
    snapshots = db.scalars(select(MembershipSnapshot).where(MembershipSnapshot.sanction_id.in_(sanction_ids))).all()
    restored = 0
    for snap in snapshots:
        if db.get(Server, snap.server_id) is not None and db.get(ServerMember, (snap.server_id, user_id)) is None:
            db.add(ServerMember(server_id=snap.server_id, user_id=user_id, role=snap.role, joined_at=snap.joined_at))
            restored += 1
        db.delete(snap)
    group_snapshots = db.scalars(select(StudyGroupMembershipSnapshot).where(
        StudyGroupMembershipSnapshot.sanction_id.in_(sanction_ids)
    )).all()
    for snap in group_snapshots:
        if db.get(StudyGroup, snap.group_id) is not None and db.scalar(select(StudyGroupMember.id).where(
            StudyGroupMember.group_id == snap.group_id, StudyGroupMember.user_id == user_id
        )) is None:
            db.add(StudyGroupMember(group_id=snap.group_id, user_id=user_id, created_at=snap.created_at))
            restored += 1
        db.delete(snap)
    return restored



class SanctionInput(BaseModel):
    sanction_type: str = Field(pattern=r"^(temporary_ban|permanent_ban|warning|temporary_restriction)$")
    reason: str = Field(min_length=8, max_length=1000)
    duration_hours: int | None = Field(default=None, ge=1, le=8760)


class IPBanInput(BaseModel):
    address: str = Field(min_length=3, max_length=64)
    reason: str = Field(min_length=8, max_length=1000)
    duration_hours: int | None = Field(default=None, ge=1, le=8760)


class DeleteAccountInput(BaseModel):
    reason: str = Field(min_length=8, max_length=1000)


class AppealInput(BaseModel):
    message: str = Field(min_length=20, max_length=2000)


class AppealDecision(BaseModel):
    status: str = Field(pattern=r"^(accepted|rejected)$")
    staff_response: str = Field(min_length=5, max_length=2000)


class ReactionInput(BaseModel):
    emoji: str = Field(min_length=1, max_length=16)


class ReplyInput(BaseModel):
    reply_to_message_id: UUID


class DraftInput(BaseModel):
    content: str = Field(max_length=10000)


class CalendarInput(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    starts_at: datetime
    ends_at: datetime | None = None
    kind: str = Field(default="event", pattern=r"^(event|homework|exam|reminder)$")
    classroom_id: UUID | None = None


class TimetableInput(BaseModel):
    weekday: int = Field(ge=0, le=6)
    starts_at: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    ends_at: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    subject: str = Field(min_length=1, max_length=80)
    room: str = Field(default="", max_length=40)


class ResourceInput(BaseModel):
    subject: str = Field(min_length=2, max_length=80)
    grade: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1200)
    resource_url: str = Field(min_length=8, max_length=1000)
    classroom_id: UUID | None = None


class QuizInput(BaseModel):
    subject: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=120)
    questions: list[dict] = Field(min_length=1, max_length=50)
    classroom_id: UUID | None = None


class QuizAttemptInput(BaseModel):
    answers: list[str] = Field(min_length=1, max_length=50)


class GroupInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    subject: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=1000)
    classroom_id: UUID | None = None


class EventInput(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    starts_at: datetime
    location: str = Field(default="", max_length=160)
    capacity: int | None = Field(default=None, ge=1, le=10000)

class PollInput(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    options: list[str] = Field(min_length=2, max_length=8)
    ends_at: datetime | None = None
    classroom_id: UUID | None = None


class PollVoteInput(BaseModel):
    option_index: int = Field(ge=0, le=7)


class TaskInput(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    due_at: datetime | None = None
    classroom_id: UUID | None = None

class ForumTopicInput(BaseModel):
    title: str = Field(min_length=4, max_length=180)
    content: str = Field(min_length=10, max_length=12000)
    category: str = Field(default="Général", min_length=2, max_length=40)
    tags: list[str] = Field(default_factory=list, max_length=8)
    classroom_id: UUID | None = None


class ForumReplyInput(BaseModel):
    content: str = Field(min_length=2, max_length=8000)



def _class_access(classroom_id: UUID | None, user: User, db: Session) -> bool:
    if classroom_id is None:
        return True
    from agora_api.features import ClassEnrollment
    return db.scalar(select(ClassEnrollment.id).where(
        ClassEnrollment.classroom_id == classroom_id, ClassEnrollment.user_id == user.id
    )) is not None


@admin_router.post("/users/{user_id}/sanctions", status_code=201)
def create_sanction(user_id: UUID, payload: SanctionInput, actor: User = CURRENT, db: Session = DB):
    roles = _staff(actor, db)
    if payload.sanction_type in {"temporary_ban", "permanent_ban"} and not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Seuls les administrateurs peuvent bannir un compte.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    if db.scalar(select(PlatformRole.id).where(PlatformRole.user_id == target.id, PlatformRole.role == "founder")):
        raise HTTPException(status_code=403, detail="Un compte fondateur ne peut pas être sanctionné par cette interface.")
    if payload.sanction_type in {"temporary_ban", "temporary_restriction"} and payload.duration_hours is None:
        raise HTTPException(status_code=422, detail="Une durée est obligatoire pour un bannissement temporaire.")
    if payload.sanction_type not in {"temporary_ban", "temporary_restriction"} and payload.duration_hours is not None:
        raise HTTPException(status_code=422, detail="La durée ne s'applique qu'au bannissement temporaire.")
    expiry = utc_now() + timedelta(hours=payload.duration_hours) if payload.duration_hours else None
    sanction = UserSanction(target_user_id=target.id, moderator_user_id=actor.id,
                            sanction_type=payload.sanction_type, reason=payload.reason.strip(), expires_at=expiry)
    db.add(sanction)
    db.flush()
    removed = expel_user(target, sanction, db) if payload.sanction_type in {"temporary_ban", "permanent_ban"} else 0
    _audit(db, actor, "user_sanction_created", payload.reason, target.id,
           {"sanction_type": payload.sanction_type, "expires_at": expiry.isoformat() if expiry else None, "expelled_memberships": removed})
    db.commit()
    return {"sanction_id": str(sanction.id), "type": sanction.sanction_type, "expelled_memberships": removed,
            "expires_at": expiry.isoformat() if expiry else None}


@admin_router.post("/users/{user_id}/ip-ban", status_code=201)
def ban_user_ip(user_id: UUID, payload: IPBanInput, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    try:
        address = str(ipaddress.ip_address(payload.address))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Adresse IP invalide.") from exc
    expiry = utc_now() + timedelta(hours=payload.duration_hours) if payload.duration_hours else None
    row = IPBan(ip_hash=ip_digest(address), reason=payload.reason.strip(), created_by=actor.id, expires_at=expiry)
    db.add(row)
    _audit(db, actor, "ip_ban_created", payload.reason, target.id, {"expires_at": expiry.isoformat() if expiry else None})
    db.commit()
    return {"id": str(row.id), "created": True, "expires_at": expiry.isoformat() if expiry else None}


@admin_router.post("/users/{user_id}/delete-account")
def archive_deleted_account(user_id: UUID, payload: DeleteAccountInput, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    if target.id == actor.id or db.scalar(select(PlatformRole.id).where(PlatformRole.user_id == target.id, PlatformRole.role == "founder")):
        raise HTTPException(status_code=403, detail="Impossible de supprimer un compte fondateur depuis cette interface.")
    profile = db.get(UserProfile, target.id)
    record = DeletedAccountRecord(user_id=target.id, former_username=target.username, former_handle=target.handle,
        former_avatar_attachment_id=UUID(profile.avatar_key) if profile and profile.avatar_key else None,
        reason=payload.reason.strip(), deleted_by=actor.id)
    if profile is not None:
        db.delete(profile)
    evidence = db.scalar(select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == target.id))
    if evidence is not None:
        (settings.school_card_dir.resolve() / evidence.storage_key).unlink(missing_ok=True)
        db.delete(evidence)
    db.add(record)
    now = utc_now()
    for member in db.scalars(select(ServerMember).where(ServerMember.user_id == target.id)).all():
        db.delete(member)
    for group_member in db.scalars(select(StudyGroupMember).where(StudyGroupMember.user_id == target.id)).all():
        db.delete(group_member)
    for session in db.scalars(select(UserSession).where(UserSession.user_id == target.id, UserSession.revoked_at.is_(None))).all():
        session.revoked_at = now
    for owned_server in db.scalars(select(Server).where(Server.owner_user_id == target.id)).all():
        owned_server.owner_user_id = actor.id
        actor_membership = db.get(ServerMember, (owned_server.id, actor.id))
        if actor_membership is None:
            db.add(ServerMember(server_id=owned_server.id, user_id=actor.id, role="owner"))
        else:
            actor_membership.role = "owner"
    for role_assignment in db.scalars(select(PlatformRole).where(PlatformRole.user_id == target.id)).all():
        db.delete(role_assignment)
    target.email = f"deleted+{target.id}@accounts.invalid"
    target.username = "Compte supprimé"
    target.handle = f"deleted_{str(target.id).replace('-', '')[:20]}"
    target.password_hash = "disabled"
    target.email_verified_at = None
    _audit(db, actor, "account_deleted", payload.reason, target.id)
    db.commit()
    return {"deleted": True, "record_id": str(record.id)}


@admin_router.get("/deleted-accounts")
def list_deleted_accounts(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    rows = db.scalars(select(DeletedAccountRecord).order_by(DeletedAccountRecord.deleted_at.desc()).limit(200)).all()
    return [{"id": str(x.id), "user_id": str(x.user_id) if x.user_id else None,
             "username": x.former_username, "handle": x.former_handle, "avatar_attachment_id": str(x.former_avatar_attachment_id) if x.former_avatar_attachment_id else None,
             "reason": x.reason, "deleted_at": x.deleted_at.isoformat()} for x in rows]


@admin_router.get("/deleted-accounts/{record_id}/avatar")
def get_deleted_account_avatar(record_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    record = db.get(DeletedAccountRecord, record_id)
    if record is None or record.former_avatar_attachment_id is None:
        raise HTTPException(status_code=404, detail="Ancienne photo introuvable.")
    attachment = db.get(Attachment, record.former_avatar_attachment_id)
    if attachment is None:
        raise HTTPException(status_code=404, detail="Ancienne photo indisponible.")
    path = settings.attachment_dir / attachment.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Ancienne photo indisponible.")
    return FileResponse(path, media_type=attachment.mime_type, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@admin_router.get("/message-trash")
def list_message_trash(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db)
    rows = db.scalars(select(MessageTrash).where(MessageTrash.purge_at > utc_now()).order_by(MessageTrash.deleted_at.desc()).limit(200)).all()
    return [{"id": str(x.id), "message_id": str(x.message_id), "server_id": str(x.server_id),
             "author_user_id": str(x.author_user_id), "content": x.content, "reason": x.reason,
             "deleted_at": x.deleted_at.isoformat(), "purge_at": x.purge_at.isoformat()} for x in rows]


@admin_router.post("/message-trash/{trash_id}/restore")
def restore_message(trash_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    row = db.get(MessageTrash, trash_id)
    if row is None or row.purge_at <= utc_now():
        raise HTTPException(status_code=404, detail="Élément de corbeille introuvable ou expiré.")
    message = db.get(Message, row.message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message original indisponible.")
    message.deleted_at = None
    db.delete(row)
    _audit(db, actor, "message_restored", "Restauration depuis la corbeille", row.author_user_id, {"message_id": str(message.id)})
    db.commit()
    return {"restored": True}


@admin_router.get("/appeals")
def staff_appeals(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db)
    rows = db.scalars(select(ModerationAppeal).order_by(ModerationAppeal.created_at.asc()).limit(200)).all()
    return [{"id": str(x.id), "sanction_id": str(x.sanction_id), "user_id": str(x.user_id),
             "message": x.message, "status": x.status, "staff_response": x.staff_response,
             "created_at": x.created_at.isoformat()} for x in rows]


@admin_router.post("/appeals/{appeal_id}/decision")
def decide_appeal(appeal_id: UUID, payload: AppealDecision, actor: User = CURRENT, db: Session = DB):
    roles = _staff(actor, db)
    appeal = db.get(ModerationAppeal, appeal_id)
    if appeal is None or appeal.status != "pending":
        raise HTTPException(status_code=404, detail="Recours introuvable ou déjà traité.")
    if payload.status == "accepted" and not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Seuls les administrateurs peuvent accepter un recours.")
    sanction = db.get(UserSanction, appeal.sanction_id)
    if sanction is None:
        raise HTTPException(status_code=404, detail="Sanction introuvable.")
    appeal.status = payload.status
    appeal.staff_response = payload.staff_response.strip()
    appeal.reviewed_by = actor.id
    appeal.reviewed_at = utc_now()
    if payload.status == "accepted":
        sanction.revoked_at = utc_now()
        if sanction.sanction_type in {"temporary_ban", "permanent_ban"}:
            restore_memberships(appeal.user_id, sanction, db)
    _audit(db, actor, "sanction_appeal_decided", payload.staff_response, appeal.user_id, {"status": payload.status})
    db.commit()
    return {"id": str(appeal.id), "status": appeal.status}


@router.get("/my-sanctions")
def my_sanctions(user: User = CURRENT, db: Session = DB):
    now = utc_now()
    rows = db.scalars(select(UserSanction).where(
        UserSanction.target_user_id == user.id,
        UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    ).order_by(UserSanction.created_at.desc())).all()
    return [{"id": str(x.id), "type": x.sanction_type, "reason": x.reason,
             "expires_at": x.expires_at.isoformat() if x.expires_at else None,
             "created_at": x.created_at.isoformat()} for x in rows]


@router.post("/appeals", status_code=201)
def submit_appeal(payload: AppealInput, user: User = CURRENT, db: Session = DB):
    now = utc_now()
    sanction = db.scalar(select(UserSanction).where(
        UserSanction.target_user_id == user.id, UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now)
    ).order_by(UserSanction.created_at.desc()))
    if sanction is None:
        raise HTTPException(status_code=404, detail="Aucune sanction active à contester.")
    existing = db.scalar(select(ModerationAppeal).where(
        ModerationAppeal.sanction_id == sanction.id, ModerationAppeal.user_id == user.id))
    if existing:
        raise HTTPException(status_code=409, detail="Un recours existe déjà pour cette sanction.")
    row = ModerationAppeal(sanction_id=sanction.id, user_id=user.id, message=payload.message.strip())
    db.add(row)
    db.commit()
    return {"id": str(row.id), "status": row.status}


@admin_router.get("/staff-audit")
def staff_audit(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db)
    platform_rows = db.scalars(select(PlatformAuditEvent).order_by(PlatformAuditEvent.created_at.desc()).limit(300)).all()
    moderation_rows = db.scalars(select(ModerationAuditLog).order_by(ModerationAuditLog.created_at.desc()).limit(300)).all()
    actions = db.scalars(select(ModerationAction).order_by(ModerationAction.created_at.desc()).limit(300)).all()
    result = [{"id": str(x.id), "actor_user_id": str(x.actor_user_id), "target_user_id": str(x.target_user_id) if x.target_user_id else None,
               "event_type": x.event_type, "reason": x.reason, "details": x.details, "created_at": x.created_at.isoformat()} for x in platform_rows]
    result += [{"id": str(x.id), "actor_user_id": str(x.actor_user_id), "target_user_id": None,
                "event_type": x.event_type, "reason": "", "details": x.details, "created_at": x.created_at.isoformat()} for x in moderation_rows]
    result += [{"id": str(x.id), "actor_user_id": str(x.moderator_user_id), "target_user_id": str(x.target_user_id) if x.target_user_id else None,
                "event_type": "moderation_action:" + x.action_type, "reason": x.reason, "details": str(x.report_id),
                "created_at": x.created_at.isoformat()} for x in actions]
    return sorted(result, key=lambda x: x["created_at"], reverse=True)[:500]



@admin_router.get("/sanctions")
def list_sanctions(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db)
    rows = db.scalars(select(UserSanction).order_by(UserSanction.created_at.desc()).limit(300)).all()
    return [{"id": str(x.id), "target_user_id": str(x.target_user_id), "type": x.sanction_type,
             "reason": x.reason, "expires_at": x.expires_at.isoformat() if x.expires_at else None,
             "revoked": x.revoked_at is not None, "created_at": x.created_at.isoformat()} for x in rows]


@admin_router.post("/sanctions/{sanction_id}/revoke")
def revoke_sanction(sanction_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    sanction = db.get(UserSanction, sanction_id)
    if sanction is None:
        raise HTTPException(status_code=404, detail="Sanction introuvable.")
    sanction.revoked_at = utc_now()
    restored = restore_memberships(sanction.target_user_id, sanction, db) if sanction.sanction_type in {"temporary_ban","permanent_ban"} else 0
    _audit(db, actor, "sanction_revoked", "Sanction levée par un fondateur", sanction.target_user_id, {"restored_memberships": restored})
    db.commit()
    return {"revoked": True, "restored_memberships": restored}


@admin_router.get("/ip-bans")
def list_ip_bans(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    rows = db.scalars(select(IPBan).order_by(IPBan.created_at.desc()).limit(200)).all()
    return [{"id": str(x.id), "reason": x.reason, "expires_at": x.expires_at.isoformat() if x.expires_at else None,
             "revoked": x.revoked_at is not None, "created_at": x.created_at.isoformat()} for x in rows]


@admin_router.post("/ip-bans/{ban_id}/revoke")
def revoke_ip_ban(ban_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    row = db.get(IPBan, ban_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Blocage IP introuvable.")
    row.revoked_at = utc_now()
    _audit(db, actor, "ip_ban_revoked", "Blocage IP levé", details={"ban_id": str(row.id)})
    db.commit()
    return {"revoked": True}


@admin_router.get("/spam-events")
def list_spam_events(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db)
    rows = db.scalars(select(SpamEvent).order_by(SpamEvent.created_at.desc()).limit(300)).all()
    return [{"id": str(x.id), "user_id": str(x.user_id), "event_type": x.event_type,
             "details": x.details, "created_at": x.created_at.isoformat()} for x in rows]

@admin_router.get("/statistics")
def admin_statistics(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    from agora_api.models import DirectMessage
    return {"users": db.scalar(select(func.count()).select_from(User)) or 0,
            "servers": db.scalar(select(func.count()).select_from(Server)) or 0,
            "messages": db.scalar(select(func.count()).select_from(Message)) or 0,
            "direct_messages": db.scalar(select(func.count()).select_from(DirectMessage)) or 0,
            "reports_open": db.scalar(select(func.count()).select_from(Report).where(Report.status.in_({"received","reviewing"}))) or 0,
            "active_sanctions": db.scalar(select(func.count()).select_from(UserSanction).where(UserSanction.revoked_at.is_(None))) or 0}


@admin_router.get("/maintenance")
def get_maintenance(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    setting = db.get(PlatformSetting, "maintenance")
    return {"maintenance": bool(setting and setting.value == "true")}


@admin_router.post("/purge-message-trash")
def purge_message_trash(actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    expired = db.scalars(select(MessageTrash).where(MessageTrash.purge_at <= utc_now())).all()
    count = len(expired)
    for row in expired:
        db.delete(row)
    db.commit()
    return {"purged": count}


@admin_router.post("/maintenance")
def set_maintenance(enabled: bool, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    setting = db.get(PlatformSetting, "maintenance")
    if setting is None:
        setting = PlatformSetting(key="maintenance", value="true" if enabled else "false", updated_by=actor.id)
        db.add(setting)
    else:
        setting.value = "true" if enabled else "false"
        setting.updated_by = actor.id
        setting.updated_at = utc_now()
    _audit(db, actor, "maintenance_changed", "Mode maintenance modifié", details={"enabled": enabled})
    db.commit()
    return {"maintenance": enabled}


@admin_router.get("/sessions/{user_id}")
def list_user_sessions(user_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    rows = db.scalars(select(UserSession).where(UserSession.user_id == user_id).order_by(UserSession.created_at.desc()).limit(100)).all()
    return [{"id": str(x.id), "created_at": x.created_at.isoformat(), "expires_at": x.expires_at.isoformat(),
             "revoked": x.revoked_at is not None} for x in rows]


@admin_router.delete("/sessions/{session_id}")
def revoke_user_session(session_id: UUID, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    row = db.get(UserSession, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    row.revoked_at = utc_now()
    _audit(db, actor, "session_revoked", "Session révoquée par un fondateur", row.user_id)
    db.commit()
    return {"revoked": True}


@router.post("/messages/{message_id}/reactions")
def toggle_reaction(message_id: UUID, payload: ReactionInput, user: User = VERIFIED, db: Session = DB):
    message = db.get(Message, message_id)
    if message is None or message.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if db.get(ServerMember, (message.server_id, user.id)) is None or not can(message.server_id, user.id, "view_channels", db, message.channel_id, "text") or not can(message.server_id, user.id, "read_messages", db, message.channel_id, "text"):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    existing = db.scalar(select(MessageReaction).where(
        MessageReaction.message_id == message.id, MessageReaction.user_id == user.id, MessageReaction.emoji == payload.emoji))
    if existing:
        db.delete(existing)
        active = False
    else:
        db.add(MessageReaction(message_id=message.id, user_id=user.id, emoji=payload.emoji))
        active = True
    db.commit()
    counts = db.execute(select(MessageReaction.emoji, func.count()).where(
        MessageReaction.message_id == message.id).group_by(MessageReaction.emoji)).all()
    return {"active": active, "reactions": [{"emoji": emoji, "count": count} for emoji, count in counts]}


@router.post("/messages/{message_id}/reply")
def reply_to_message(message_id: UUID, payload: ReplyInput, user: User = VERIFIED, db: Session = DB):
    message = db.get(Message, message_id)
    parent = db.get(Message, payload.reply_to_message_id)
    if message is None or parent is None or message.deleted_at is not None or parent.deleted_at is not None or message.server_id != parent.server_id:
        raise HTTPException(status_code=404, detail="Message ou message cité introuvable.")
    if db.get(ServerMember, (message.server_id, user.id)) is None or message.author_user_id != user.id or not can(message.server_id, user.id, "view_channels", db, message.channel_id, "text") or not can(message.server_id, user.id, "read_messages", db, message.channel_id, "text") or not can(message.server_id, user.id, "view_channels", db, parent.channel_id, "text") or not can(message.server_id, user.id, "read_messages", db, parent.channel_id, "text"):
        raise HTTPException(status_code=403, detail="Seul l'auteur peut associer une réponse à son message.")
    db.merge(MessageReply(message_id=message.id, reply_to_message_id=parent.id))
    db.commit()
    return {"message_id": str(message.id), "reply_to_message_id": str(parent.id)}


@router.post("/messages/{message_id}/pin")
def pin_message(message_id: UUID, user: User = VERIFIED, db: Session = DB):
    message = db.get(Message, message_id)
    if message is None or message.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if db.get(ServerMember, (message.server_id, user.id)) is None or not can(message.server_id, user.id, "view_channels", db, message.channel_id, "text") or not can(message.server_id, user.id, "read_messages", db, message.channel_id, "text") or not (message.author_user_id == user.id or can(message.server_id, user.id, "manage_messages", db, message.channel_id, "text")):
        raise HTTPException(status_code=403, detail="Permission d'épingler refusée.")
    if db.scalar(select(MessagePin.id).where(MessagePin.message_id == message.id)) is None:
        db.add(MessagePin(message_id=message.id, server_id=message.server_id, pinned_by=user.id))
        db.commit()
    return {"pinned": True}


@router.get("/servers/{server_id}/pins")
def list_pins(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès refusé.")
    rows = db.scalars(select(MessagePin).where(MessagePin.server_id == server_id).order_by(MessagePin.created_at.desc())).all()
    visible = []
    for pin in rows:
        message = db.get(Message, pin.message_id)
        if message is not None and message.deleted_at is None and can(server_id, user.id, "view_channels", db, message.channel_id, "text") and can(server_id, user.id, "read_messages", db, message.channel_id, "text"):
            visible.append({"message_id": str(pin.message_id), "pinned_by": str(pin.pinned_by), "created_at": pin.created_at.isoformat(), "content": message.content})
    return visible


@router.put("/channels/{channel_id}/draft")
def save_draft(channel_id: UUID, payload: DraftInput, user: User = VERIFIED, db: Session = DB):
    from agora_api.models import ServerChannel
    channel = db.get(ServerChannel, channel_id)
    if channel is None or db.get(ServerMember, (channel.server_id, user.id)) is None:
        raise HTTPException(status_code=404, detail="Salon introuvable.")
    row = db.scalar(select(MessageDraft).where(MessageDraft.user_id == user.id, MessageDraft.channel_id == channel.id))
    if row is None:
        row = MessageDraft(user_id=user.id, channel_id=channel.id, content=payload.content)
        db.add(row)
    else:
        row.content = payload.content
        row.updated_at = utc_now()
    db.commit()
    return {"saved": True, "updated_at": row.updated_at.isoformat()}


@router.delete("/channels/{channel_id}/draft")
def delete_draft(channel_id: UUID, user: User = VERIFIED, db: Session = DB):
    row = db.scalar(select(MessageDraft).where(MessageDraft.user_id == user.id, MessageDraft.channel_id == channel_id))
    if row is not None:
        db.delete(row)
        db.commit()
    return {"deleted": True}


@router.get("/channels/{channel_id}/draft")
def get_draft(channel_id: UUID, user: User = VERIFIED, db: Session = DB):
    row = db.scalar(select(MessageDraft).where(MessageDraft.user_id == user.id, MessageDraft.channel_id == channel_id))
    return {"content": row.content if row else ""}


@router.get("/search")
def search_messages(q: str, server_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    term = q.strip()
    if len(term) < 2 or len(term) > 100:
        raise HTTPException(status_code=422, detail="La recherche doit contenir entre 2 et 100 caractères.")
    statement = select(Message).where(Message.deleted_at.is_(None), Message.content.ilike(f"%{term}%"))
    if server_id:
        if db.get(ServerMember, (server_id, user.id)) is None:
            raise HTTPException(status_code=403, detail="Accès refusé.")
        statement = statement.where(Message.server_id == server_id)
    else:
        memberships = select(ServerMember.server_id).where(ServerMember.user_id == user.id)
        statement = statement.where(Message.server_id.in_(memberships))
    rows = db.scalars(statement.order_by(Message.created_at.desc()).limit(300)).all()
    rows = [x for x in rows if can(x.server_id, user.id, "view_channels", db, x.channel_id, "text") and can(x.server_id, user.id, "read_messages", db, x.channel_id, "text")]
    rows = rows[:100]
    return [{"id": str(x.id), "server_id": str(x.server_id), "author_id": str(x.author_user_id),
             "content": x.content, "created_at": x.created_at.isoformat()} for x in rows]


@router.get("/calendar")
def list_calendar(classroom_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    if classroom_id and not _class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Calendrier réservé aux membres de cette classe.")
    statement = select(CalendarEvent).where(or_(CalendarEvent.classroom_id.is_(None), CalendarEvent.classroom_id == classroom_id) if classroom_id else CalendarEvent.classroom_id.is_(None))
    rows = db.scalars(statement.order_by(CalendarEvent.starts_at.asc()).limit(300)).all()
    return [{"id": str(x.id), "title": x.title, "description": x.description, "starts_at": x.starts_at.isoformat(),
             "ends_at": x.ends_at.isoformat() if x.ends_at else None, "kind": x.kind,
             "classroom_id": str(x.classroom_id) if x.classroom_id else None} for x in rows]


@router.post("/calendar", status_code=201)
def create_calendar_event(payload: CalendarInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Tu dois appartenir à cette classe.")
    if payload.ends_at and payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=422, detail="La fin doit être après le début.")
    row = CalendarEvent(creator_id=user.id, **payload.model_dump())
    db.add(row); db.commit()
    return {"id": str(row.id)}


@router.get("/timetable")
def list_timetable(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(TimetableEntry).where(TimetableEntry.user_id == user.id).order_by(TimetableEntry.weekday, TimetableEntry.starts_at)).all()
    return [{"id": str(x.id), "weekday": x.weekday, "starts_at": x.starts_at, "ends_at": x.ends_at, "subject": x.subject, "room": x.room} for x in rows]


@router.post("/timetable", status_code=201)
def add_timetable(payload: TimetableInput, user: User = VERIFIED, db: Session = DB):
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=422, detail="L'heure de fin doit être après le début.")
    row = TimetableEntry(user_id=user.id, **payload.model_dump()); db.add(row); db.commit()
    return {"id": str(row.id)}


@router.get("/resources")
def list_resources(classroom_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    if classroom_id and not _class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    statement = select(StudyResource)
    if classroom_id:
        statement = statement.where(or_(StudyResource.classroom_id.is_(None), StudyResource.classroom_id == classroom_id))
    else:
        statement = statement.where(StudyResource.classroom_id.is_(None))
    rows = db.scalars(statement.order_by(StudyResource.created_at.desc()).limit(300)).all()
    return [{"id": str(x.id), "subject": x.subject, "grade": x.grade, "title": x.title,
             "description": x.description, "resource_url": x.resource_url, "classroom_id": str(x.classroom_id) if x.classroom_id else None} for x in rows]


@router.post("/resources", status_code=201)
def add_resource(payload: ResourceInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    if not payload.resource_url.startswith(("https://", "http://")):
        raise HTTPException(status_code=422, detail="L'adresse de la ressource doit être une URL HTTP(S).")
    row = StudyResource(author_user_id=user.id, **payload.model_dump()); db.add(row); db.commit()
    return {"id": str(row.id)}


@router.get("/quizzes")
def list_quizzes(classroom_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    statement = select(StudyQuiz)
    if classroom_id:
        if not _class_access(classroom_id, user, db):
            raise HTTPException(status_code=403, detail="Accès refusé.")
        statement = statement.where(or_(StudyQuiz.classroom_id.is_(None), StudyQuiz.classroom_id == classroom_id))
    else:
        statement = statement.where(StudyQuiz.classroom_id.is_(None))
    rows = db.scalars(statement.order_by(StudyQuiz.created_at.desc()).limit(100)).all()
    result = []
    for item in rows:
        questions = json.loads(item.questions_json)
        public_questions = [{key: value for key, value in question.items() if key != "answer"} for question in questions]
        result.append({"id": str(item.id), "subject": item.subject, "title": item.title, "questions": public_questions})
    return result


@router.post("/quizzes", status_code=201)
def create_quiz(payload: QuizInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    for question in payload.questions:
        if not isinstance(question.get("question"), str) or not isinstance(question.get("options"), list) or not isinstance(question.get("answer"), str):
            raise HTTPException(status_code=422, detail="Chaque question doit contenir question, options et answer.")
        options = question["options"]
        if len(options) < 2 or len(options) > 6 or question["answer"] not in options or any(not isinstance(option, str) for option in options):
            raise HTTPException(status_code=422, detail="Options invalides ou réponse absente des choix.")
    serialized = json.dumps(payload.questions, ensure_ascii=False)
    if len(serialized) > 19000:
        raise HTTPException(status_code=413, detail="Le quiz est trop volumineux.")
    row = StudyQuiz(creator_id=user.id, classroom_id=payload.classroom_id, subject=payload.subject,
                    title=payload.title, questions_json=serialized)
    db.add(row); db.commit()
    return {"id": str(row.id)}


@router.post("/quizzes/{quiz_id}/attempt")
def attempt_quiz(quiz_id: UUID, payload: QuizAttemptInput, user: User = VERIFIED, db: Session = DB):
    quiz = db.get(StudyQuiz, quiz_id)
    if quiz is None or not _class_access(quiz.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Quiz introuvable.")
    questions = json.loads(quiz.questions_json)
    if len(payload.answers) != len(questions):
        raise HTTPException(status_code=422, detail="Il faut répondre à toutes les questions.")
    results = [{"correct": answer == question["answer"], "correct_answer": question["answer"]}
               for question, answer in zip(questions, payload.answers, strict=True)]
    score = sum(1 for result in results if result["correct"])
    return {"score": score, "total": len(questions), "results": results}


@router.get("/groups")
def list_groups(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(StudyGroup).where(
        or_(StudyGroup.classroom_id.is_(None), StudyGroup.classroom_id.in_(
            select(__import__("agora_api.features", fromlist=["ClassEnrollment"]).ClassEnrollment.classroom_id).where(
                __import__("agora_api.features", fromlist=["ClassEnrollment"]).ClassEnrollment.user_id == user.id)))
    ).order_by(StudyGroup.created_at.desc()).limit(200)).all()
    return [{"id": str(x.id), "name": x.name, "subject": x.subject, "description": x.description,
             "classroom_id": str(x.classroom_id) if x.classroom_id else None} for x in rows]


@router.post("/groups", status_code=201)
def create_group(payload: GroupInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    row = StudyGroup(creator_id=user.id, **payload.model_dump()); db.add(row); db.flush()
    db.add(StudyGroupMember(group_id=row.id, user_id=user.id)); db.commit()
    return {"id": str(row.id)}


@router.post("/groups/{group_id}/join")
def join_group(group_id: UUID, user: User = VERIFIED, db: Session = DB):
    group = db.get(StudyGroup, group_id)
    if group is None or not _class_access(group.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Groupe introuvable.")
    if db.scalar(select(StudyGroupMember.id).where(StudyGroupMember.group_id == group.id, StudyGroupMember.user_id == user.id)) is None:
        db.add(StudyGroupMember(group_id=group.id, user_id=user.id)); db.commit()
    return {"joined": True}


@router.get("/events")
def list_events(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(CommunityEvent).order_by(CommunityEvent.starts_at.asc()).limit(200)).all()
    return [{"id": str(x.id), "title": x.title, "description": x.description, "starts_at": x.starts_at.isoformat(),
             "location": x.location, "capacity": x.capacity} for x in rows]


@router.post("/events", status_code=201)
def create_event(payload: EventInput, user: User = VERIFIED, db: Session = DB):
    row = CommunityEvent(creator_id=user.id, **payload.model_dump()); db.add(row); db.commit()
    return {"id": str(row.id)}


@router.post("/events/{event_id}/rsvp")
def rsvp_event(event_id: UUID, user: User = VERIFIED, db: Session = DB):
    event = db.get(CommunityEvent, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Événement introuvable.")
    count = db.scalar(select(func.count()).select_from(EventRSVP).where(EventRSVP.event_id == event.id)) or 0
    existing = db.scalar(select(EventRSVP.id).where(EventRSVP.event_id == event.id, EventRSVP.user_id == user.id))
    if existing is None:
        if event.capacity is not None and count >= event.capacity:
            raise HTTPException(status_code=409, detail="Événement complet.")
        db.add(EventRSVP(event_id=event.id, user_id=user.id)); db.commit()
    return {"registered": True}


@router.get("/polls")
def list_polls(classroom_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    if classroom_id and not _class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux membres de cette classe.")
    statement = select(WorkspacePoll)
    if classroom_id:
        statement = statement.where(or_(WorkspacePoll.classroom_id.is_(None), WorkspacePoll.classroom_id == classroom_id))
    else:
        statement = statement.where(WorkspacePoll.classroom_id.is_(None))
    rows = db.scalars(statement.order_by(WorkspacePoll.created_at.desc()).limit(200)).all()
    if not rows:
        return []
    poll_ids = [poll.id for poll in rows]
    votes = db.scalars(select(WorkspacePollVote).where(WorkspacePollVote.poll_id.in_(poll_ids))).all()
    counts_by_poll: dict[UUID, list[int]] = {
        poll.id: [0] * len(json.loads(poll.options_json)) for poll in rows
    }
    my_votes: dict[UUID, int] = {}
    for vote in votes:
        if vote.option_index < len(counts_by_poll[vote.poll_id]):
            counts_by_poll[vote.poll_id][vote.option_index] += 1
        if vote.user_id == user.id:
            my_votes[vote.poll_id] = vote.option_index
    now = utc_now()
    result = []
    for poll in rows:
        options = json.loads(poll.options_json)
        ends_at = poll.ends_at
        if ends_at and ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=UTC)
        counts = counts_by_poll[poll.id]
        result.append({
            "id": str(poll.id), "title": poll.title, "options": options, "counts": counts,
            "total_votes": sum(counts), "my_vote": my_votes.get(poll.id),
            "ends_at": poll.ends_at.isoformat() if poll.ends_at else None,
            "closed": bool(ends_at and ends_at <= now),
            "classroom_id": str(poll.classroom_id) if poll.classroom_id else None,
        })
    return result


@router.post("/polls", status_code=201)
def create_poll(payload: PollInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Tu dois appartenir à cette classe.")
    options = [item.strip() for item in payload.options]
    if any(not item or len(item) > 80 for item in options) or len({item.casefold() for item in options}) != len(options):
        raise HTTPException(status_code=422, detail="Les choix doivent être distincts et contenir entre 1 et 80 caractères.")
    ends_at = payload.ends_at
    if ends_at and ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=UTC)
    if ends_at and ends_at <= utc_now():
        raise HTTPException(status_code=422, detail="La date de fin doit être dans le futur.")
    row = WorkspacePoll(creator_id=user.id, classroom_id=payload.classroom_id, title=payload.title,
                        options_json=json.dumps(options, ensure_ascii=False), ends_at=ends_at)
    db.add(row); db.commit()
    return {"id": str(row.id)}


@router.post("/polls/{poll_id}/vote")
def vote_poll(poll_id: UUID, payload: PollVoteInput, user: User = VERIFIED, db: Session = DB):
    poll = db.get(WorkspacePoll, poll_id)
    if poll is None or not _class_access(poll.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Sondage introuvable.")
    options = json.loads(poll.options_json)
    if payload.option_index >= len(options):
        raise HTTPException(status_code=422, detail="Ce choix n'existe pas.")
    ends_at = poll.ends_at.replace(tzinfo=UTC) if poll.ends_at and poll.ends_at.tzinfo is None else poll.ends_at
    if ends_at and ends_at <= utc_now():
        raise HTTPException(status_code=409, detail="Ce sondage est terminé.")
    vote = db.scalar(select(WorkspacePollVote).where(
        WorkspacePollVote.poll_id == poll.id, WorkspacePollVote.user_id == user.id
    ))
    if vote:
        vote.option_index = payload.option_index
    else:
        db.add(WorkspacePollVote(poll_id=poll.id, user_id=user.id, option_index=payload.option_index))
    db.commit()
    return {"voted": True}


@router.get("/tasks")
def list_tasks(classroom_id: UUID | None = None, user: User = VERIFIED, db: Session = DB):
    if classroom_id and not _class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux membres de cette classe.")
    statement = select(StudyTask)
    if classroom_id:
        statement = statement.where(or_(StudyTask.classroom_id.is_(None), StudyTask.classroom_id == classroom_id))
    else:
        statement = statement.where(StudyTask.classroom_id.is_(None))
    rows = db.scalars(statement.order_by(StudyTask.due_at.asc().nullslast(), StudyTask.created_at.desc()).limit(300)).all()
    if not rows:
        return []
    task_ids = [task.id for task in rows]
    completions = db.scalars(select(StudyTaskCompletion).where(StudyTaskCompletion.task_id.in_(task_ids))).all()
    completed_by_me = {item.task_id for item in completions if item.user_id == user.id}
    completion_counts: dict[UUID, int] = {}
    for item in completions:
        completion_counts[item.task_id] = completion_counts.get(item.task_id, 0) + 1
    return [{
        "id": str(task.id), "title": task.title, "description": task.description,
        "due_at": task.due_at.isoformat() if task.due_at else None,
        "completed": task.id in completed_by_me, "completion_count": completion_counts.get(task.id, 0),
        "classroom_id": str(task.classroom_id) if task.classroom_id else None,
    } for task in rows]


@router.post("/tasks", status_code=201)
def create_task(payload: TaskInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Tu dois appartenir à cette classe.")
    row = StudyTask(creator_id=user.id, **payload.model_dump())
    db.add(row); db.commit()
    return {"id": str(row.id)}


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: UUID, user: User = VERIFIED, db: Session = DB):
    task = db.get(StudyTask, task_id)
    if task is None or not _class_access(task.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Tâche introuvable.")
    existing = db.scalar(select(StudyTaskCompletion.id).where(
        StudyTaskCompletion.task_id == task.id, StudyTaskCompletion.user_id == user.id
    ))
    if existing is None:
        db.add(StudyTaskCompletion(task_id=task.id, user_id=user.id)); db.commit()
    return {"completed": True}


@router.delete("/tasks/{task_id}/complete")
def uncomplete_task(task_id: UUID, user: User = VERIFIED, db: Session = DB):
    task = db.get(StudyTask, task_id)
    if task is None or not _class_access(task.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Tâche introuvable.")
    db.query(StudyTaskCompletion).filter(
        StudyTaskCompletion.task_id == task.id, StudyTaskCompletion.user_id == user.id
    ).delete(synchronize_session=False)
    db.commit()
    return {"completed": False}



@router.get("/forum")
def list_forum_topics(classroom_id: UUID | None = None, category: str | None = None, q: str = "", user: User = VERIFIED, db: Session = DB):
    if classroom_id and not _class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux membres de cette classe.")
    statement = select(ForumTopic)
    if classroom_id:
        statement = statement.where(or_(ForumTopic.classroom_id.is_(None), ForumTopic.classroom_id == classroom_id))
    else:
        statement = statement.where(ForumTopic.classroom_id.is_(None))
    if category and category != "Toutes":
        statement = statement.where(ForumTopic.category == category)
    term = q.strip()
    if term:
        statement = statement.where(or_(ForumTopic.title.ilike(f"%{term}%"), ForumTopic.content.ilike(f"%{term}%")))
    topics = db.scalars(statement.order_by(ForumTopic.is_pinned.desc(), ForumTopic.updated_at.desc()).limit(200)).all()
    result = []
    for topic in topics:
        author = db.get(User, topic.author_id)
        reply_count = db.scalar(select(func.count()).select_from(ForumReply).where(ForumReply.topic_id == topic.id)) or 0
        result.append({"id": str(topic.id), "title": topic.title, "content": topic.content,
            "category": topic.category, "tags": json.loads(topic.tags_json), "is_pinned": topic.is_pinned,
            "author_id": str(topic.author_id), "author_name": author.username if author else "Compte supprimé",
            "author_handle": author.handle if author else "", "reply_count": reply_count,
            "created_at": topic.created_at.isoformat(), "updated_at": topic.updated_at.isoformat() if topic.updated_at else None})
    return result


@router.post("/forum", status_code=201)
def create_forum_topic(payload: ForumTopicInput, user: User = VERIFIED, db: Session = DB):
    if payload.classroom_id and not _class_access(payload.classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Tu dois appartenir à cette classe.")
    tags = list(dict.fromkeys(tag.strip().lstrip("#")[:30] for tag in payload.tags if tag.strip()))[:8]
    row = ForumTopic(author_id=user.id, classroom_id=payload.classroom_id, title=payload.title.strip(),
        content=payload.content.strip(), category=payload.category.strip(), tags_json=json.dumps(tags, ensure_ascii=False))
    db.add(row)
    db.commit()
    return {"id": str(row.id)}


@router.get("/forum/{topic_id}/replies")
def list_forum_replies(topic_id: UUID, user: User = VERIFIED, db: Session = DB):
    topic = db.get(ForumTopic, topic_id)
    if topic is None or not _class_access(topic.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Discussion introuvable.")
    replies = db.scalars(select(ForumReply).where(ForumReply.topic_id == topic.id).order_by(ForumReply.created_at.asc()).limit(500)).all()
    result = []
    for reply in replies:
        author = db.get(User, reply.author_id)
        result.append({"id": str(reply.id), "author_id": str(reply.author_id),
            "author_name": author.username if author else "Compte supprimé",
            "author_handle": author.handle if author else "", "content": reply.content,
            "created_at": reply.created_at.isoformat()})
    return result


@router.post("/forum/{topic_id}/replies", status_code=201)
def create_forum_reply(topic_id: UUID, payload: ForumReplyInput, user: User = VERIFIED, db: Session = DB):
    topic = db.get(ForumTopic, topic_id)
    if topic is None or not _class_access(topic.classroom_id, user, db):
        raise HTTPException(status_code=404, detail="Discussion introuvable.")
    reply = ForumReply(topic_id=topic.id, author_id=user.id, content=payload.content.strip())
    topic.updated_at = utc_now()
    db.add(reply)
    db.commit()
    return {"id": str(reply.id)}


@router.post("/badges/{user_id}/{badge_key}")
def award_badge(user_id: UUID, badge_key: str, reason: str, actor: User = CURRENT, db: Session = DB):
    _staff(actor, db, founder=True)
    target = db.get(User, user_id)
    if target is None or len(badge_key) > 40 or len(reason) > 300:
        raise HTTPException(status_code=404, detail="Compte ou badge invalide.")
    if db.scalar(select(UserBadge.id).where(UserBadge.user_id == target.id, UserBadge.badge_key == badge_key)) is None:
        db.add(UserBadge(user_id=target.id, badge_key=badge_key, reason=reason, awarded_by=actor.id))
        _audit(db, actor, "badge_awarded", reason, target.id, {"badge_key": badge_key}); db.commit()
    return {"awarded": True}


@router.get("/badges/me")
def my_badges(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(UserBadge).where(UserBadge.user_id == user.id).order_by(UserBadge.created_at.desc())).all()
    return [{"badge_key": x.badge_key, "reason": x.reason, "created_at": x.created_at.isoformat()} for x in rows]
