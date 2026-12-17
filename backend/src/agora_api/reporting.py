from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from agora_api.database import get_db
from agora_api.models import (
    ModerationAction,
    ModerationAuditLog,
    ModerationNotification,
    PlatformRole,
    Report,
    ReportEvidence,
    User,
    UserSession,
)
from agora_api.settings import settings

router = APIRouter(tags=["reports", "moderation"])
DB_DEPENDENCY = Depends(get_db)
SCREENSHOT_FILE = File(...)

MAX_EVIDENCE_BYTES = 5 * 1024 * 1024
ALLOWED_REASONS = {
    "harassment",
    "insults",
    "threat",
    "inappropriate_content",
    "spam",
    "discrimination",
    "other",
}
ALLOWED_DECISIONS = {
    "dismiss",
    "warning",
    "remove_message",
    "temporary_restriction",
    "temporary_ban",
    "permanent_ban",
}
STAFF_ROLES = {"moderator", "admin", "founder"}


def _current_user(
    authorization: str | None = Header(default=None),
    db: Session = DB_DEPENDENCY,
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentification requise.")
    token = authorization.removeprefix("Bearer ").strip()
    if len(token) < 32 or len(token) > 512:
        raise HTTPException(status_code=401, detail="Session invalide.")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = datetime.now(UTC)
    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=401, detail="Session invalide ou expirée.")
    user = row[1]
    if user.verification_status != "verified":
        raise HTTPException(status_code=403, detail="Compte non vérifié.")
    return user


USER_DEPENDENCY = Depends(_current_user)


def _require_staff(user: User, db: Session) -> set[str]:
    roles = set(
        db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == user.id)).all()
    )
    if not roles.intersection(STAFF_ROLES):
        raise HTTPException(status_code=403, detail="Accès réservé à l'équipe AGORA.")
    return roles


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
    screenshot: UploadFile = SCREENSHOT_FILE,
    user: User = USER_DEPENDENCY,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if reason not in ALLOWED_REASONS:
        raise HTTPException(status_code=422, detail="Motif de signalement invalide.")
    if not message_id.strip():
        raise HTTPException(status_code=422, detail="Message à signaler manquant.")

    existing = db.scalar(
        select(Report).where(
            Report.reporter_user_id == user.id,
            Report.message_id == message_id,
            Report.status.in_({"received", "reviewing"}),
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Ce message a déjà été signalé.")

    data = await screenshot.read(MAX_EVIDENCE_BYTES + 1)
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Capture trop volumineuse (5 Mo maximum).")
    detected_type = _image_type(data)
    if detected_type is None:
        raise HTTPException(
            status_code=415,
            detail="Format refusé. Utilisez une capture PNG, JPEG ou WebP.",
        )

    evidence_root = settings.report_evidence_dir.resolve()
    evidence_root.mkdir(parents=True, exist_ok=True)
    evidence_id = uuid4()
    storage_name = f"{secrets.token_hex(24)}{'.png' if detected_type == 'image/png' else '.jpg' if detected_type == 'image/jpeg' else '.webp'}"
    destination = evidence_root / storage_name
    destination.write_bytes(data)

    report = Report(
        id=uuid4(),
        reporter_user_id=user.id,
        message_id=message_id,
        reason=reason,
        description=description.strip(),
        status="received",
    )
    evidence = ReportEvidence(
        id=evidence_id,
        report_id=report.id,
        storage_key=storage_name,
        mime_type=detected_type,
        byte_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    db.add_all([report, evidence])
    staff_ids = set(
        db.scalars(
            select(PlatformRole.user_id).where(
                PlatformRole.role.in_(STAFF_ROLES)
            )
        ).all()
    )
    db.add_all(
        [
            ModerationNotification(
                id=uuid4(),
                recipient_user_id=staff_id,
                report_id=report.id,
            )
            for staff_id in staff_ids
        ]
    )
    db.add(
        ModerationAuditLog(
            id=uuid4(),
            actor_user_id=user.id,
            report_id=report.id,
            event_type="report_created",
            details="{}",
        )
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
    return {"id": str(report.id), "status": report.status, "message": "Signalement transmis."}


@router.get("/moderation/reports")
def list_reports(
    status: str | None = None,
    user: User = Depends(_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, str]]:
    _require_staff(user, db)
    query = select(Report).order_by(Report.created_at.asc())
    if status:
        if status not in {"received", "reviewing", "action_taken", "dismissed"}:
            raise HTTPException(status_code=422, detail="Statut invalide.")
        query = query.where(Report.status == status)
    return [
        {
            "id": str(item.id),
            "message_id": item.message_id,
            "reporter_user_id": str(item.reporter_user_id),
            "reason": item.reason,
            "description": item.description,
            "status": item.status,
            "created_at": item.created_at.isoformat(),
        }
        for item in db.scalars(query).all()
    ]


@router.get("/moderation/reports/{report_id}/evidence")
def get_report_evidence(
    report_id: UUID,
    user: User = Depends(_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    _require_staff(user, db)
    evidence = db.scalar(select(ReportEvidence).where(ReportEvidence.report_id == report_id))
    if evidence is None:
        raise HTTPException(status_code=404, detail="Preuve introuvable.")
    return {
        "evidence_id": str(evidence.id),
        "mime_type": evidence.mime_type,
        "byte_size": evidence.byte_size,
        "sha256": evidence.sha256,
        "download_path": f"/api/v1/moderation/evidence/{evidence.id}",
    }


@router.get("/moderation/evidence/{evidence_id}")
def download_report_evidence(
    evidence_id: UUID,
    user: User = Depends(_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    _require_staff(user, db)
    evidence = db.get(ReportEvidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Preuve introuvable.")
    root = settings.report_evidence_dir.resolve()
    file_path = (root / evidence.storage_key).resolve()
    if file_path.parent != root or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Preuve indisponible.")
    return FileResponse(
        file_path,
        media_type=evidence.mime_type,
        filename=f"preuve-{evidence.id}",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.get("/moderation/notifications")
def list_moderation_notifications(
    user: User = USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> list[dict[str, str]]:
    _require_staff(user, db)
    notifications = db.scalars(
        select(ModerationNotification)
        .where(ModerationNotification.recipient_user_id == user.id)
        .order_by(ModerationNotification.created_at.desc())
        .limit(100)
    ).all()
    return [
        {
            "id": str(item.id),
            "report_id": str(item.report_id),
            "read": str(item.read_at is not None).lower(),
            "created_at": item.created_at.isoformat(),
        }
        for item in notifications
    ]


@router.post("/moderation/notifications/{notification_id}/read")
def mark_moderation_notification_read(
    notification_id: UUID,
    user: User = USER_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> dict[str, str]:
    _require_staff(user, db)
    notification = db.scalar(
        select(ModerationNotification).where(
            ModerationNotification.id == notification_id,
            ModerationNotification.recipient_user_id == user.id,
        )
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification introuvable.")
    notification.read_at = datetime.now(UTC)
    db.commit()
    return {"id": str(notification.id), "status": "read"}


@router.post("/moderation/reports/{report_id}/decision")
def decide_report(
    report_id: UUID,
    decision: str = Form(...),
    reason: str = Form(min_length=5, max_length=2000),
    duration_hours: int | None = Form(default=None, ge=1, le=8760),
    user: User = Depends(_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    roles = _require_staff(user, db)
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Signalement introuvable.")
    if report.status in {"action_taken", "dismissed"}:
        raise HTTPException(status_code=409, detail="Ce dossier est déjà clôturé.")
    if decision not in ALLOWED_DECISIONS:
        raise HTTPException(status_code=422, detail="Décision invalide.")
    if decision != "dismiss" and decision != "warning" and not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Cette sanction exige un administrateur.")
    if decision in {"temporary_restriction", "temporary_ban"} and duration_hours is None:
        raise HTTPException(status_code=422, detail="Une durée est obligatoire.")
    if decision not in {"temporary_restriction", "temporary_ban"} and duration_hours is not None:
        raise HTTPException(status_code=422, detail="Durée non applicable à cette décision.")

    report.status = "dismissed" if decision == "dismiss" else "action_taken"
    action = ModerationAction(
        id=uuid4(),
        report_id=report.id,
        moderator_user_id=user.id,
        action_type=decision,
        reason=reason.strip(),
        duration_hours=duration_hours,
    )
    db.add(action)
    db.add(
        ModerationAuditLog(
            id=uuid4(),
            actor_user_id=user.id,
            report_id=report.id,
            event_type="moderation_decision",
            details=f'{{"decision":"{decision}"}}',
        )
    )
    db.commit()
    return {"id": str(report.id), "status": report.status, "decision": decision}
