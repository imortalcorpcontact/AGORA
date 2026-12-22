from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, require_staff, require_verified
from agora_api.database import get_db
from agora_api.file_validation import FileValidationError, store_private_file, validate_image
from agora_api.models import (
    Message,
    MessageTrash,
    ModerationAction,
    ModerationAuditLog,
    ModerationNotification,
    PlatformRole,
    Report,
    ReportEvidence,
    ServerMember,
    User,
    UserSanction,
)
from agora_api.settings import settings
from agora_api.workspace import _audit, expel_user

router = APIRouter(tags=["reports", "moderation"])
DB = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(current_user)
VERIFIED_USER_DEPENDENCY = Depends(require_verified)
SCREENSHOT_UPLOAD = File(...)
MAX_EVIDENCE_BYTES = 5 * 1024 * 1024
ALLOWED_REASONS = {"harassment", "insults", "threat", "inappropriate_content", "spam", "discrimination", "other"}
ALLOWED_DECISIONS = {"dismiss", "warning", "remove_message", "temporary_restriction", "temporary_ban", "permanent_ban"}
STAFF_ROLES = {"moderator", "admin", "founder"}


def _image_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.post("/reports", status_code=201)
async def create_report(
    message_id: str = Form(min_length=1, max_length=64),
    reason: str = Form(min_length=2, max_length=40),
    description: str = Form(default="", max_length=2000),
    screenshot: UploadFile = SCREENSHOT_UPLOAD,
    user: User = VERIFIED_USER_DEPENDENCY,
    db: Session = DB,
) -> dict[str, str]:
    if reason not in ALLOWED_REASONS:
        raise HTTPException(status_code=422, detail="Motif de signalement invalide.")
    try:
        message_uuid = UUID(message_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Identifiant de message invalide.") from exc
    message = db.get(Message, message_uuid)
    if message is None or message.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if db.get(ServerMember, (message.server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Tu dois être membre du serveur pour signaler ce message.")
    if message.author_user_id == user.id:
        raise HTTPException(status_code=422, detail="Tu ne peux pas signaler ton propre message.")
    existing = db.scalar(select(Report).where(
        Report.reporter_user_id == user.id, Report.message_id == str(message.id),
        Report.status.in_({"received", "reviewing"}),
    ))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Ce message a déjà été signalé par toi.")
    data = await screenshot.read(MAX_EVIDENCE_BYTES + 1)
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Capture trop volumineuse (5 Mo maximum).")
    detected_type = _image_type(data)
    if detected_type is None:
        raise HTTPException(status_code=415, detail="Format refusé. Utilise une capture PNG, JPEG ou WebP.")
    try:
        validate_image(data, detected_type)
    except FileValidationError as exc:
        raise HTTPException(status_code=415, detail="Image invalide.") from exc
    root = settings.report_evidence_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}[detected_type]
    storage_name = secrets.token_hex(24) + suffix
    destination = root / storage_name
    store_private_file(root, storage_name, data)
    report = Report(
        id=uuid4(), reporter_user_id=user.id, target_user_id=message.author_user_id,
        message_id=str(message.id), reason=reason, description=description.strip(), status="received",
    )
    evidence = ReportEvidence(
        id=uuid4(), report_id=report.id, storage_key=storage_name, mime_type=detected_type,
        byte_size=len(data), sha256=hashlib.sha256(data).hexdigest(),
    )
    staff_ids = set(db.scalars(select(PlatformRole.user_id).where(PlatformRole.role.in_(STAFF_ROLES))).all())
    db.add_all([report, evidence])
    db.add_all([ModerationNotification(id=uuid4(), recipient_user_id=staff_id, report_id=report.id) for staff_id in staff_ids])
    db.add(ModerationAuditLog(id=uuid4(), actor_user_id=user.id, report_id=report.id, event_type="report_created", details="{}"))
    try:
        db.commit()
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
    return {"id": str(report.id), "status": report.status, "message": "Signalement transmis à l'équipe AGORA."}


@router.get("/reports/mine")
def my_reports(user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    """Return only the signed-in member's own reports, without moderation evidence."""
    rows = db.scalars(
        select(Report)
        .where(Report.reporter_user_id == user.id)
        .order_by(Report.created_at.desc())
        .limit(100)
    ).all()
    return [
        {
            "id": str(item.id),
            "message_id": item.message_id,
            "reason": item.reason,
            "description": item.description,
            "status": item.status,
            "created_at": item.created_at.isoformat(),
        }
        for item in rows
    ]


@router.get("/moderation/reports")
def list_reports(status: str | None = None, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    query = select(Report).order_by(Report.created_at.asc())
    if status:
        if status not in {"received", "reviewing", "action_taken", "dismissed"}:
            raise HTTPException(status_code=422, detail="Statut invalide.")
        query = query.where(Report.status == status)
    return [{
        "id": str(item.id), "message_id": item.message_id,
        "reporter_user_id": str(item.reporter_user_id),
        "target_user_id": str(item.target_user_id) if item.target_user_id else "",
        "reason": item.reason, "description": item.description, "status": item.status,
        "created_at": item.created_at.isoformat(),
    } for item in db.scalars(query).all()]


@router.get("/moderation/reports/{report_id}/evidence")
def get_report_evidence(report_id: UUID, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    evidence = db.scalar(select(ReportEvidence).where(ReportEvidence.report_id == report_id))
    if evidence is None:
        raise HTTPException(status_code=404, detail="Preuve introuvable.")
    return {"evidence_id": str(evidence.id), "mime_type": evidence.mime_type,
            "byte_size": evidence.byte_size, "sha256": evidence.sha256,
            "download_path": f"/api/v1/moderation/evidence/{evidence.id}"}


@router.get("/moderation/evidence/{evidence_id}")
def download_report_evidence(evidence_id: UUID, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    evidence = db.get(ReportEvidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Preuve introuvable.")
    root = settings.report_evidence_dir.resolve()
    file_path = (root / evidence.storage_key).resolve()
    if file_path.parent != root or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Preuve indisponible.")
    return FileResponse(file_path, media_type=evidence.mime_type, filename=f"preuve-{evidence.id}",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                 "Content-Security-Policy": "default-src 'none'; sandbox"})


@router.get("/moderation/notifications")
def list_moderation_notifications(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    rows = db.scalars(select(ModerationNotification).where(
        ModerationNotification.recipient_user_id == user.id
    ).order_by(ModerationNotification.created_at.desc()).limit(100)).all()
    return [{"id": str(item.id), "report_id": str(item.report_id),
             "read": item.read_at is not None, "created_at": item.created_at.isoformat()} for item in rows]


@router.post("/moderation/notifications/read-all")
def mark_all_notifications_read(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    """Mark only the authenticated staff member's moderation notifications as read."""
    require_staff(user, db)
    rows = db.scalars(select(ModerationNotification).where(
        ModerationNotification.recipient_user_id == user.id,
        ModerationNotification.read_at.is_(None),
    )).all()
    now = datetime.now(UTC)
    for item in rows:
        item.read_at = now
    db.commit()
    return {"updated": len(rows), "status": "read"}


@router.post("/moderation/notifications/{notification_id}/read")
def mark_notification_read(notification_id: UUID, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    item = db.scalar(select(ModerationNotification).where(
        ModerationNotification.id == notification_id, ModerationNotification.recipient_user_id == user.id
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Notification introuvable.")
    item.read_at = datetime.now(UTC)
    db.commit()
    return {"id": str(item.id), "status": "read"}


@router.post("/moderation/reports/{report_id}/review")
def take_report_for_review(report_id: UUID, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    """Move a new report into review and record which staff member took the action."""
    require_staff(user, db)
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Signalement introuvable.")
    if report.status != "received":
        raise HTTPException(status_code=409, detail="Ce signalement a déjà été pris en charge ou clôturé.")
    report.status = "reviewing"
    db.add(ModerationAuditLog(
        id=uuid4(), actor_user_id=user.id, report_id=report.id,
        event_type="moderation_review_started", details="{}",
    ))
    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.post("/moderation/reports/{report_id}/decision")
def decide_report(
    report_id: UUID,
    decision: str = Form(...),
    reason: str = Form(min_length=5, max_length=2000),
    duration_hours: int | None = Form(default=None, ge=1, le=8760),
    user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
):
    roles = require_staff(user, db)
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Signalement introuvable.")
    if report.status in {"action_taken", "dismissed"}:
        raise HTTPException(status_code=409, detail="Ce dossier est déjà clôturé.")
    if decision not in ALLOWED_DECISIONS:
        raise HTTPException(status_code=422, detail="Décision invalide.")
    if decision not in {"dismiss", "warning"} and not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Cette sanction exige un administrateur.")
    if decision in {"temporary_restriction", "temporary_ban"} and duration_hours is None:
        raise HTTPException(status_code=422, detail="Une durée est obligatoire.")
    if decision not in {"temporary_restriction", "temporary_ban"} and duration_hours is not None:
        raise HTTPException(status_code=422, detail="Durée non applicable à cette décision.")
    if decision != "dismiss" and report.target_user_id is None:
        raise HTTPException(status_code=409, detail="La cible du signalement est indisponible.")
    target = db.get(User, report.target_user_id) if report.target_user_id else None
    if target and db.scalar(select(PlatformRole.id).where(PlatformRole.user_id == target.id, PlatformRole.role == "founder")):
        raise HTTPException(status_code=403, detail="Les comptes fondateurs sont protégés contre les sanctions.")
    if decision == "remove_message":
        try:
            message = db.get(Message, UUID(report.message_id))
        except ValueError:
            message = None
        if message is None:
            raise HTTPException(status_code=404, detail="Message original introuvable.")
        message.deleted_at = datetime.now(UTC)
        db.add(MessageTrash(
            message_id=message.id, server_id=message.server_id, author_user_id=message.author_user_id,
            content=message.content, deleted_by=user.id, reason=reason.strip(),
            purge_at=datetime.now(UTC) + timedelta(days=30),
        ))
    if decision in {"warning", "temporary_restriction", "temporary_ban", "permanent_ban"}:
        expiry = datetime.now(UTC) + timedelta(hours=duration_hours) if duration_hours else None
        sanction = UserSanction(
            id=uuid4(), target_user_id=report.target_user_id, moderator_user_id=user.id,
            sanction_type=decision, reason=reason.strip(), expires_at=expiry,
        )
        db.add(sanction)
        db.flush()
        if decision in {"temporary_ban", "permanent_ban"} and target is not None:
            expelled = expel_user(target, sanction, db)
            _audit(db, user, "user_banned", reason.strip(), target.id,
                   {"sanction_type": decision, "expelled_memberships": expelled,
                    "expires_at": expiry.isoformat() if expiry else None})
    report.status = "dismissed" if decision == "dismiss" else "action_taken"
    db.add(ModerationAction(
        id=uuid4(), report_id=report.id, moderator_user_id=user.id,
        target_user_id=report.target_user_id, action_type=decision,
        reason=reason.strip(), duration_hours=duration_hours,
    ))
    db.add(ModerationAuditLog(
        id=uuid4(), actor_user_id=user.id, report_id=report.id,
        event_type="moderation_decision", details='{"decision":"' + decision + '"}',
    ))
    db.commit()
    return {"id": str(report.id), "status": report.status, "decision": decision,
            "target_user_id": str(report.target_user_id) if report.target_user_id else ""}
