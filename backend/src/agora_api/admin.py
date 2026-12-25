from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff
from agora_api.database import get_db
from agora_api.features import ClassEnrollment, Classroom, ServerBoost
from agora_api.models import (
    AppNotification,
    Attachment,
    CalendarEvent,
    CommunityEvent,
    DeletedAccountRecord,
    DirectConversation,
    DirectMessage,
    EmailAction,
    EventRSVP,
    ForumReply,
    ForumTopic,
    FriendRequest,
    LoginChallenge,
    MembershipSnapshot,
    Message,
    MessageDraft,
    MessagePin,
    MessageReaction,
    MessageTrash,
    ModerationAppeal,
    ModerationNotification,
    PlatformAuditEvent,
    PlatformRole,
    SchoolCardEvidence,
    Server,
    ServerEmoji,
    ServerInvite,
    ServerJoinRequest,
    ServerMember,
    ServerMemberRole,
    SpamEvent,
    StudyGroup,
    StudyGroupMembershipSnapshot,
    StudyQuiz,
    StudyTask,
    StudyTaskCompletion,
    Suggestion,
    SuggestionVote,
    SupportMessage,
    TimetableEntry,
    TwoFactorSecret,
    User,
    UserBadge,
    UserCharterAcceptance,
    UserProfile,
    UserSanction,
    UserSession,
    VoiceRoom,
    WorkspacePoll,
    WorkspacePollVote,
)
from agora_api.settings import settings

router = APIRouter(prefix="/admin", tags=["administration"])
DB = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(current_user)


class RoleChange(BaseModel):
    user_id: str = Field(min_length=36, max_length=36)
    role: str = Field(pattern=r"^(moderator|admin|teacher|cpe|school_admin|school_staff|parent)$")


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
    enrollment_rows = db.execute(
        select(ClassEnrollment, Classroom)
        .join(Classroom, Classroom.id == ClassEnrollment.classroom_id)
        .where(ClassEnrollment.user_id.in_(user_ids))
        .order_by(ClassEnrollment.created_at.desc())
    ).all() if user_ids else []
    selected_establishments: dict[UUID, str] = {}
    for enrollment, classroom in enrollment_rows:
        selected_establishments.setdefault(enrollment.user_id, classroom.establishment)
    return [
        {
            "id": str(item.id),
            "email": item.email,
            "username": item.username,
            "handle": item.handle,
            "account_type": item.account_type,
            "requested_role": item.requested_role,
            "created_at": item.created_at.isoformat(),
            "email_verified": item.email_verified_at is not None,
            "school_card_uploaded": item.id in evidence_user_ids,
            "selected_establishment": selected_establishments.get(item.id, ""),
            "verification_status": item.verification_status,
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
        db.add(PlatformAuditEvent(actor_user_id=actor.id, target_user_id=target.id,
                                  event_type="platform_role_granted", reason=f"Rôle attribué : {payload.role}"))
        db.commit()
    return {"user_id": str(target.id), "role": payload.role}


@router.delete("/roles/{user_id}/{role}")
def revoke_role(user_id: str, role: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent retirer les rôles du personnel.")
    if role not in {"moderator", "admin", "teacher", "cpe", "school_admin", "school_staff", "parent"}:
        raise HTTPException(status_code=403, detail="Le rôle fondateur ne peut pas être retiré.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    assignment = db.scalar(select(PlatformRole).where(PlatformRole.user_id == target.id, PlatformRole.role == role))
    if assignment is not None:
        db.delete(assignment)
        db.add(PlatformAuditEvent(actor_user_id=actor.id, target_user_id=target.id,
                                  event_type="platform_role_revoked", reason=f"Rôle retiré : {role}"))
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



class AdminBoostChange(BaseModel):
    user_id: str = Field(min_length=36, max_length=36)
    server_id: str = Field(min_length=36, max_length=36)
    quantity: int = Field(ge=1, le=1000000)


def _require_admin(actor: User, db: Session) -> set[str]:
    roles = require_staff(actor, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs.")
    return roles


@router.get("/entitlements/users")
def entitlement_users(q: str = "", actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    query = select(User).order_by(User.username.asc()).limit(500)
    if q.strip():
        needle = f"%{q.strip().lower()}%"
        query = query.where(
            User.username.ilike(needle) | User.handle.ilike(needle) | User.email.ilike(needle)
        )
    users = db.scalars(query).all()
    return [
        {"id": str(item.id), "username": item.username, "handle": item.handle, "email": item.email}
        for item in users
    ]


@router.put("/entitlements/boost")
def grant_user_boost(payload: AdminBoostChange, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    if not db.get(Server, payload.server_id):
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    row = db.scalar(select(ServerBoost).where(
        ServerBoost.user_id == target.id, ServerBoost.server_id == payload.server_id,
    ))
    if row is None:
        row = ServerBoost(user_id=target.id, server_id=payload.server_id, active=True, quantity=payload.quantity)
        db.add(row)
    else:
        row.active = True
        row.quantity = payload.quantity
    db.commit()
    return {"user_id": str(target.id), "server_id": payload.server_id, "quantity": row.quantity}


@router.get("/accounts")
def managed_accounts(q: str = "", actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    query = select(User).order_by(User.created_at.desc()).limit(500)
    if q.strip():
        needle = f"%{q.strip().lower()}%"
        query = query.where(User.username.ilike(needle) | User.handle.ilike(needle) | User.email.ilike(needle))
    rows = db.scalars(query).all()
    now = datetime.now(UTC)
    return [{
        "id": str(item.id), "username": item.username, "handle": item.handle,
        "email": item.email, "verification_status": item.verification_status,
        "roles": sorted(db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == item.id)).all()),
        "suspended": db.scalar(select(UserSanction.id).where(
            UserSanction.target_user_id == item.id,
            UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
            UserSanction.revoked_at.is_(None),
            (UserSanction.expires_at.is_(None) | (UserSanction.expires_at > now)),
        ).limit(1)) is not None,
    } for item in rows]


@router.post("/accounts/{user_id}/suspend")
def suspend_account(user_id: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = _require_admin(actor, db)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    target_roles = set(db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == target.id)).all())
    if "founder" in target_roles or (target_roles.intersection({"admin", "moderator"}) and "founder" not in roles):
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent suspendre un membre de l’équipe.")
    if target.id == actor.id:
        raise HTTPException(status_code=409, detail="Tu ne peux pas suspendre ton propre compte.")
    existing = db.scalar(select(UserSanction.id).where(
        UserSanction.target_user_id == target.id, UserSanction.sanction_type == "permanent_ban",
        UserSanction.revoked_at.is_(None),
    ))
    if existing is None:
        db.add(UserSanction(target_user_id=target.id, moderator_user_id=actor.id,
            sanction_type="permanent_ban", reason="Suspension administrative du compte."))
    now = datetime.now(UTC)
    for session in db.scalars(select(UserSession).where(
        UserSession.user_id == target.id, UserSession.revoked_at.is_(None)
    )).all():
        session.revoked_at = now
    db.commit()
    return {"user_id": str(target.id), "suspended": True}


@router.post("/accounts/{user_id}/restore")
def restore_account(user_id: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    now = datetime.now(UTC)
    sanctions = db.scalars(select(UserSanction).where(
        UserSanction.target_user_id == target.id, UserSanction.sanction_type == "permanent_ban",
        UserSanction.reason == "Suspension administrative du compte.",
        UserSanction.revoked_at.is_(None),
    )).all()
    for sanction in sanctions:
        sanction.revoked_at = now
    db.commit()
    return {"user_id": str(target.id), "suspended": False}


@router.get("/servers")
def managed_servers(q: str = "", actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    query = select(Server, User).join(User, User.id == Server.owner_user_id).order_by(Server.created_at.desc()).limit(500)
    if q.strip():
        needle = f"%{q.strip().lower()}%"
        query = query.where(Server.name.ilike(needle) | User.handle.ilike(needle))
    return [{
        "id": str(server.id), "name": server.name, "description": server.description,
        "visibility": server.visibility, "category": server.category,
        "owner": owner.username, "owner_handle": owner.handle,
    } for server, owner in db.execute(query).all()]


@router.delete("/servers/{server_id}")
def delete_managed_server(server_id: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    if server.category == "Classes" and "founder" not in require_staff(actor, db):
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent supprimer un serveur de classe.")
    db.delete(server)
    db.commit()
    return {"server_id": server_id, "deleted": True}


@router.delete("/accounts/{user_id}")
def delete_account(user_id: str, actor: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    _require_admin(actor, db)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    target_roles = set(db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == target.id)).all())
    if "founder" in target_roles or (target_roles.intersection({"admin", "moderator"}) and "founder" not in _require_admin(actor, db)):
        raise HTTPException(status_code=403, detail="Seuls les fondateurs peuvent supprimer un membre de l’équipe.")
    if target.id == actor.id:
        raise HTTPException(status_code=409, detail="Tu ne peux pas supprimer ton propre compte.")
    user_id = target.id

    # Remove user-authored content and personal activity before anonymizing the
    # account. Messages from other users in shared channels remain untouched.
    message_ids = list(db.scalars(select(Message.id).where(Message.author_user_id == user_id)).all())
    conversation_ids = list(db.scalars(select(DirectConversation.id).where(
        or_(DirectConversation.user_low_id == user_id, DirectConversation.user_high_id == user_id)
    )).all())
    direct_message_ids = list(db.scalars(
        select(DirectMessage.id).where(DirectMessage.conversation_id.in_(conversation_ids))
    ).all()) if conversation_ids else []
    profile = db.get(UserProfile, user_id)
    profile_keys = []
    if profile is not None:
        profile_keys = [key for key in (profile.avatar_key, profile.banner_key) if key]
        db.delete(profile)

    attachment_query = select(Attachment.storage_key).where(
        or_(
            Attachment.uploader_id == user_id,
            Attachment.message_id.in_(message_ids) if message_ids else False,
            Attachment.direct_message_id.in_(direct_message_ids) if direct_message_ids else False,
            Attachment.id.in_(select(ServerEmoji.attachment_id).where(ServerEmoji.creator_user_id == user_id)),
        )
    )
    attachment_keys = list(db.scalars(attachment_query).all())
    db.execute(delete(Attachment).where(
        or_(
            Attachment.uploader_id == user_id,
            Attachment.message_id.in_(message_ids) if message_ids else False,
            Attachment.direct_message_id.in_(direct_message_ids) if direct_message_ids else False,
            Attachment.id.in_(select(ServerEmoji.attachment_id).where(ServerEmoji.creator_user_id == user_id)),
        )
    ))

    # Delete message metadata first, then the actual messages.
    db.execute(delete(MessageReaction).where(MessageReaction.user_id == user_id))
    db.execute(delete(MessagePin).where(MessagePin.pinned_by == user_id))
    db.execute(delete(MessageDraft).where(MessageDraft.user_id == user_id))
    db.execute(delete(MessageTrash).where(
        or_(MessageTrash.author_user_id == user_id, MessageTrash.deleted_by == user_id)
    ))
    db.execute(delete(Message).where(Message.author_user_id == user_id))
    db.execute(delete(DirectMessage).where(DirectMessage.id.in_(direct_message_ids))) if direct_message_ids else None
    db.execute(delete(DirectConversation).where(DirectConversation.id.in_(conversation_ids))) if conversation_ids else None

    # Erase complete private conversation threads and support history.
    db.execute(delete(FriendRequest).where(
        or_(FriendRequest.sender_id == user_id, FriendRequest.recipient_id == user_id)
    ))
    db.execute(delete(SupportMessage).where(
        or_(SupportMessage.conversation_user_id == user_id, SupportMessage.sender_user_id == user_id)
    ))
    db.execute(delete(ServerJoinRequest).where(ServerJoinRequest.user_id == user_id))
    db.execute(delete(ServerMemberRole).where(ServerMemberRole.user_id == user_id))
    db.execute(delete(ServerMember).where(ServerMember.user_id == user_id))
    db.execute(delete(ClassEnrollment).where(ClassEnrollment.user_id == user_id))
    db.execute(delete(SuggestionVote).where(SuggestionVote.user_id == user_id))
    db.execute(delete(AppNotification).where(AppNotification.recipient_id == user_id))
    db.execute(delete(ModerationNotification).where(ModerationNotification.recipient_user_id == user_id))
    db.execute(delete(ModerationAppeal).where(ModerationAppeal.user_id == user_id))
    db.execute(delete(UserBadge).where(or_(UserBadge.user_id == user_id, UserBadge.awarded_by == user_id)))
    db.execute(delete(SpamEvent).where(SpamEvent.user_id == user_id))
    db.execute(delete(MembershipSnapshot).where(MembershipSnapshot.user_id == user_id))
    db.execute(delete(StudyGroupMembershipSnapshot).where(StudyGroupMembershipSnapshot.user_id == user_id))
    db.execute(delete(EventRSVP).where(EventRSVP.user_id == user_id))
    db.execute(delete(WorkspacePollVote).where(WorkspacePollVote.user_id == user_id))
    db.execute(delete(StudyTaskCompletion).where(StudyTaskCompletion.user_id == user_id))
    db.execute(delete(TimetableEntry).where(TimetableEntry.user_id == user_id))

    # Remove content created by the account and its dependent activity.
    db.execute(delete(ForumReply).where(ForumReply.author_id == user_id))
    db.execute(delete(ForumTopic).where(ForumTopic.author_id == user_id))
    db.execute(delete(StudyGroup).where(StudyGroup.creator_id == user_id))
    db.execute(delete(WorkspacePoll).where(WorkspacePoll.creator_id == user_id))
    db.execute(delete(StudyTask).where(StudyTask.creator_id == user_id))
    db.execute(delete(StudyQuiz).where(StudyQuiz.creator_id == user_id))
    db.execute(delete(CalendarEvent).where(CalendarEvent.creator_id == user_id))
    db.execute(delete(CommunityEvent).where(CommunityEvent.creator_id == user_id))
    db.execute(delete(Suggestion).where(Suggestion.author_user_id == user_id))
    db.execute(delete(ServerInvite).where(ServerInvite.creator_id == user_id))
    db.execute(delete(VoiceRoom).where(VoiceRoom.created_by == user_id))
    db.execute(delete(ServerEmoji).where(ServerEmoji.creator_user_id == user_id))

    # Clear authentication, verification, membership and account history.
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
    db.execute(delete(PlatformRole).where(PlatformRole.user_id == user_id))
    db.execute(delete(UserCharterAcceptance).where(UserCharterAcceptance.user_id == user_id))
    db.execute(delete(EmailAction).where(EmailAction.user_id == user_id))
    db.execute(delete(LoginChallenge).where(LoginChallenge.user_id == user_id))
    db.execute(delete(TwoFactorSecret).where(TwoFactorSecret.user_id == user_id))
    db.execute(delete(PlatformAuditEvent).where(
        or_(PlatformAuditEvent.actor_user_id == user_id, PlatformAuditEvent.target_user_id == user_id)
    ))
    db.execute(delete(DeletedAccountRecord).where(
        or_(DeletedAccountRecord.user_id == user_id, DeletedAccountRecord.deleted_by == user_id)
    ))
    evidence = db.scalar(select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == user_id))
    evidence_key = evidence.storage_key if evidence is not None else None
    if evidence is not None:
        db.delete(evidence)

    # Keep only moderation records that may be needed for safeguarding or a
    # legal obligation; the account itself is irreversibly anonymized.
    target.username = "Compte supprimé"
    target.handle = f"deleted_{str(target.id).replace('-', '')[:24]}"
    target.email = f"deleted+{target.id}@accounts.agora.invalid"
    target.password_hash = secrets.token_hex(64)
    target.school_establishment = ""
    target.requested_role = None
    target.verification_status = "rejected"
    target.email_verified_at = None
    db.commit()

    def remove_private_file(root, key: str) -> None:
        base = root.resolve()
        path = (base / key).resolve()
        if path.parent == base:
            path.unlink(missing_ok=True)

    for key in attachment_keys:
        remove_private_file(settings.attachment_dir, key)
    for key in profile_keys:
        remove_private_file(settings.attachment_dir, key)
    if evidence_key:
        remove_private_file(settings.school_card_dir, evidence_key)
    return {
        "user_id": str(user_id),
        "deleted": True,
        "anonymized": True,
        "messages_deleted": len(message_ids),
        "direct_messages_deleted": len(direct_message_ids),
        "attachments_deleted": len(attachment_keys),
    }



class FounderMessageDeletion(BaseModel):
    reason: str = Field(min_length=8, max_length=1000)


@router.delete("/messages/{message_id}")
def founder_delete_any_message(
    message_id: UUID,
    payload: FounderMessageDeletion,
    actor: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Action réservée aux fondateurs.")
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if message.deleted_at is not None:
        return {"message_id": str(message.id), "deleted": True, "already_deleted": True}
    message.deleted_at = datetime.now(UTC)
    db.add(MessageTrash(
        message_id=message.id, server_id=message.server_id, author_user_id=message.author_user_id,
        content=message.content, deleted_by=actor.id, reason=payload.reason.strip(),
        purge_at=datetime.now(UTC) + timedelta(days=30),
    ))
    db.add(PlatformAuditEvent(
        actor_user_id=actor.id,
        target_user_id=message.author_user_id,
        target_message_id=message.id,
        event_type="founder_message_deleted",
        reason=payload.reason.strip(),
        details=f'{{"server_id":"{message.server_id}","channel_id":"{message.channel_id or ""}"}}',
    ))
    db.commit()
    return {"message_id": str(message.id), "deleted": True}


@router.get("/audit")
def founder_audit_log(
    limit: int = 100,
    actor: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
):
    roles = require_staff(actor, db)
    if "founder" not in roles:
        raise HTTPException(status_code=403, detail="Journal réservé aux fondateurs.")
    safe_limit = max(1, min(limit, 200))
    rows = db.scalars(
        select(PlatformAuditEvent).order_by(PlatformAuditEvent.created_at.desc()).limit(safe_limit)
    ).all()
    return [{
        "id": str(row.id),
        "actor_user_id": str(row.actor_user_id),
        "target_user_id": str(row.target_user_id) if row.target_user_id else None,
        "target_message_id": str(row.target_message_id) if row.target_message_id else None,
        "event_type": row.event_type,
        "reason": row.reason,
        "details": row.details,
        "created_at": row.created_at.isoformat(),
    } for row in rows]
