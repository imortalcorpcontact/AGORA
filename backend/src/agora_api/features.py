from __future__ import annotations

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    and_,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from agora_api.auth import require_staff, require_verified
from agora_api.database import get_db
from agora_api.file_validation import FileValidationError, validate_image
from agora_api.models import (
    Attachment,
    Base,
    DeletedAccountRecord,
    PlatformRole,
    Server,
    ServerMember,
    User,
    UserSanction,
    UUIDType,
    utc_now,
)
from agora_api.settings import settings

router = APIRouter(prefix="/features", tags=["classes", "boosts", "premium", "resources"])
DB = Depends(get_db)
VERIFIED = Depends(require_verified)


def sanitize_animated_gif(data: bytes) -> bytes:
    try:
        validate_image(data, "image/gif", allow_animation=True)
    except FileValidationError as exc:
        raise HTTPException(status_code=415, detail="GIF invalide.") from exc
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format != "GIF" or source.n_frames < 2:
                raise ValueError("GIF animé requis.")
            if source.width > 2048 or source.height > 2048 or source.width * source.height * source.n_frames > 20_000_000:
                raise ValueError("Dimensions GIF trop importantes.")
            frames = []
            durations = []
            for index in range(source.n_frames):
                source.seek(index)
                frames.append(source.convert("RGBA").copy())
                durations.append(max(50, min(int(source.info.get("duration", 100)), 1000)))
            output = BytesIO()
            frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:],
                           duration=durations, loop=0, disposal=2, optimize=True)
            return output.getvalue()
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise HTTPException(status_code=415, detail="GIF animé invalide ou trop volumineux.") from exc


PLANS = {
    "plus": {"name": "AGORA Plus", "features": ["Couleur de profil personnalisée", "Bannière et avatar animés", "Limites de fichiers étendues", "Options de personnalisation avancées"], "duration_days": 30},
}


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (UniqueConstraint("establishment", "school_year", "grade", "section", name="uq_classroom_identity"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    establishment: Mapped[str] = mapped_column(String(120), nullable=False, default="Établissement AGORA")
    school_year: Mapped[str] = mapped_column(String(9), nullable=False)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    section: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ClassEnrollment(Base):
    __tablename__ = "class_enrollments"
    __table_args__ = (UniqueConstraint("user_id", "school_year", name="uq_class_enrollment_year"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    classroom_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    school_year: Mapped[str] = mapped_column(String(9), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ClassDelegate(Base):
    __tablename__ = "class_delegates"
    __table_args__ = (UniqueConstraint("classroom_id", "user_id", name="uq_class_delegate"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    classroom_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    assigned_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ClassMessage(Base):
    __tablename__ = "class_messages"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    classroom_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    content: Mapped[str] = mapped_column(String(4000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ServerBoost(Base):
    __tablename__ = "server_boosts"
    __table_args__ = (UniqueConstraint("server_id", "user_id", name="uq_server_boost_user"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (CheckConstraint("status IN ('pending_payment','active','expired','cancelled')", name="ck_subscriptions_status"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending_payment")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CashAppointment(Base):
    __tablename__ = "cash_appointments"
    __table_args__ = (CheckConstraint("status IN ('requested','confirmed','completed','cancelled')", name="ck_cash_appointments_status"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False)
    preferred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="requested")
    payment_status: Mapped[str] = mapped_column(String(12), nullable=False, default="unpaid")
    staff_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ProfileAppearance(Base):
    __tablename__ = "profile_appearances"
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#8275d8")
    background_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#17171c")
    text_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#ececf0")
    avatar_gif_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    banner_gif_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ServerWordFilter(Base):
    __tablename__ = "server_word_filters"
    __table_args__ = (UniqueConstraint("server_id", "normalized_word", name="uq_server_word_filter"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    word: Mapped[str] = mapped_column(String(80), nullable=False)
    normalized_word: Mapped[str] = mapped_column(String(80), nullable=False)
    created_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)


class StudyResource(Base):
    __tablename__ = "study_resources"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    author_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(1200), nullable=False, default="")
    resource_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ClassroomCreate(BaseModel):
    school_year: str = Field(pattern=r"^20\d{2}-20\d{2}$")
    grade: str = Field(pattern=r"^(6e|5e|4e|3e|2nde|1re|Terminale)$")
    section: int = Field(ge=1, le=20)
    establishment: str = Field(default="Établissement AGORA", min_length=2, max_length=120)


class EnrollmentInput(BaseModel):
    classroom_id: UUID


class DelegateInput(BaseModel):
    user_id: UUID


class ClassMessageInput(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class AppointmentInput(BaseModel):
    plan: str = Field(pattern=r"^plus$")
    preferred_at: datetime | None = None


class AppointmentDecision(BaseModel):
    status: str = Field(pattern=r"^(confirmed|completed|cancelled)$")
    payment_received: bool = False
    staff_note: str = Field(default="", max_length=500)


class AppearanceInput(BaseModel):
    accent_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    background_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    text_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")


class WordInput(BaseModel):
    word: str = Field(min_length=2, max_length=80)


class ResourceInput(BaseModel):
    title: str = Field(min_length=4, max_length=140)
    subject: str = Field(min_length=2, max_length=80)
    grade: str = Field(min_length=2, max_length=20)
    description: str = Field(default="", max_length=1200)
    resource_url: str = Field(min_length=8, max_length=1000)


def is_staff(user: User, db: Session) -> set[str]:
    return require_staff(user, db)


def is_admin(user: User, db: Session) -> set[str]:
    roles = require_staff(user, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Action réservée aux administrateurs AGORA.")
    return roles


def active_premium(user_id: UUID, db: Session) -> bool:
    now = datetime.now(UTC)
    return db.scalar(select(Subscription.id).where(
        Subscription.user_id == user_id, Subscription.status == "active",
        (Subscription.expires_at.is_(None)) | (Subscription.expires_at > now),
    )) is not None


def class_payload(item: Classroom, server_id: UUID | None = None) -> dict:
    return {"id": str(item.id), "establishment": item.establishment, "school_year": item.school_year,
            "grade": item.grade, "section": item.section, "name": f"{item.grade} {item.section}",
            "server_id": str(server_id) if server_id else None}


def ensure_class_server(classroom: Classroom, owner: User, db: Session) -> Server:
    # Serialize first-time provisioning so concurrent enrollments cannot create duplicate servers.
    db.execute(select(Classroom.id).where(Classroom.id == classroom.id).with_for_update())
    marker = f"classroom:{classroom.id}"

    def verified_platform_owner(candidate: User | None) -> User | None:
        if candidate is None or candidate.verification_status != "verified":
            return None
        roles = set(db.scalars(
            select(PlatformRole.role).where(PlatformRole.user_id == candidate.id)
        ).all())
        return candidate if roles.intersection({"admin", "founder"}) else None

    def find_platform_owner() -> User | None:
        return db.scalar(
            select(User)
            .join(PlatformRole, PlatformRole.user_id == User.id)
            .where(
                PlatformRole.role.in_({"admin", "founder"}),
                User.verification_status == "verified",
            )
            .order_by(PlatformRole.created_at.asc())
        )

    server = db.scalar(select(Server).where(Server.category == "Classes", Server.tags == marker))
    if server is None:
        server_owner = verified_platform_owner(owner) or find_platform_owner()
        if server_owner is None:
            raise HTTPException(
                status_code=503,
                detail="Impossible de créer le serveur de classe : aucun responsable AGORA vérifié n'est disponible.",
            )
        server = Server(
            id=uuid4(), owner_user_id=server_owner.id,
            name=f"{classroom.grade} {classroom.section} · {classroom.school_year}",
            description=f"Serveur privé de la classe {classroom.grade} {classroom.section}.",
            visibility="private", school_establishment=classroom.establishment,
            category="Classes", subcategory=classroom.grade, tags=marker,
        )
        db.add(server)
        db.flush()
    else:
        current_owner = db.get(User, server.owner_user_id)
        if verified_platform_owner(current_owner) is None:
            replacement_owner = find_platform_owner()
            if replacement_owner is None:
                raise HTTPException(
                    status_code=503,
                    detail="Impossible de sécuriser le serveur de classe : aucun responsable AGORA vérifié n'est disponible.",
                )
            server.owner_user_id = replacement_owner.id

    members = db.scalars(
        select(ServerMember).where(ServerMember.server_id == server.id)
    ).all()
    member_ids = set()
    for member in members:
        member_ids.add(member.user_id)
        if member.user_id == server.owner_user_id:
            member.role = "owner"
        elif member.role == "owner":
            # A class enrollee must never become owner merely by joining.
            member.role = "member"

    enrollments = db.scalars(
        select(ClassEnrollment).where(ClassEnrollment.classroom_id == classroom.id)
    ).all()
    for enrollment in enrollments:
        deleted_account = db.scalar(select(DeletedAccountRecord.id).where(DeletedAccountRecord.user_id == enrollment.user_id))
        if deleted_account is not None:
            continue
        active_ban = db.scalar(select(UserSanction.id).where(
            UserSanction.target_user_id == enrollment.user_id,
            UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
            UserSanction.revoked_at.is_(None),
            (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > datetime.now(UTC)),
        ))
        if active_ban is not None:
            continue
        if enrollment.user_id not in member_ids:
            role = "owner" if enrollment.user_id == server.owner_user_id else "member"
            db.add(ServerMember(server_id=server.id, user_id=enrollment.user_id, role=role))
            member_ids.add(enrollment.user_id)

    if server.owner_user_id not in member_ids:
        db.add(ServerMember(server_id=server.id, user_id=server.owner_user_id, role="owner"))
    return server

@router.get("/public/classes")
def public_classes(db: Session = DB):
    rows = db.scalars(select(Classroom).order_by(Classroom.school_year.desc(), Classroom.grade, Classroom.section)).all()
    return [class_payload(item) for item in rows]


@router.get("/classes")
def list_classes(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(Classroom).order_by(Classroom.school_year.desc(), Classroom.grade, Classroom.section)).all()
    return [class_payload(item) for item in rows]


@router.post("/admin/classes", status_code=201)
def create_class(payload: ClassroomCreate, user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    existing = db.scalar(select(Classroom).where(
        Classroom.establishment == payload.establishment, Classroom.school_year == payload.school_year,
        Classroom.grade == payload.grade, Classroom.section == payload.section,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Cette classe existe déjà.")
    item = Classroom(**payload.model_dump())
    db.add(item)
    db.flush()
    server = ensure_class_server(item, user, db)
    db.commit()
    return class_payload(item, server.id)


@router.post("/classes/me", status_code=201)
def enroll(payload: EnrollmentInput, user: User = VERIFIED, db: Session = DB):
    classroom = db.get(Classroom, payload.classroom_id)
    if classroom is None:
        raise HTTPException(status_code=404, detail="Classe introuvable.")
    if not user.school_establishment:
        raise HTTPException(status_code=403, detail="Ton établissement doit être confirmé par l’équipe AGORA avant toute inscription à une classe.")
    if classroom.establishment != user.school_establishment:
        raise HTTPException(status_code=403, detail="Cette classe appartient à un autre établissement que celui vérifié sur ton compte.")
    current = db.scalar(select(ClassEnrollment).where(
        ClassEnrollment.user_id == user.id, ClassEnrollment.school_year == classroom.school_year,
    ))
    if current:
        if current.classroom_id == classroom.id:
            return {"enrolled": True, "classroom": class_payload(classroom)}
        raise HTTPException(status_code=409, detail="Tu es déjà inscrit dans une classe pour cette année scolaire. Contacte l'administration pour la modifier.")
    db.add(ClassEnrollment(classroom_id=classroom.id, user_id=user.id, school_year=classroom.school_year))
    db.flush()
    server = ensure_class_server(classroom, user, db)
    db.commit()
    return {"enrolled": True, "classroom": class_payload(classroom, server.id), "server_id": str(server.id)}


@router.get("/classes/me")
def my_class(user: User = VERIFIED, db: Session = DB):
    enrollment = db.scalar(select(ClassEnrollment).where(ClassEnrollment.user_id == user.id).order_by(ClassEnrollment.created_at.desc()))
    if enrollment is None:
        return {"classroom": None, "is_delegate": False}
    classroom = db.get(Classroom, enrollment.classroom_id)
    delegate = db.scalar(select(ClassDelegate.id).where(ClassDelegate.classroom_id == classroom.id, ClassDelegate.user_id == user.id))
    server = db.scalar(select(Server).where(Server.category == "Classes", Server.tags == f"classroom:{classroom.id}"))
    if server is None:
        server = ensure_class_server(classroom, user, db)
        db.commit()
    return {"classroom": class_payload(classroom, server.id), "server_id": str(server.id), "is_delegate": delegate is not None}


@router.get("/admin/classes/{classroom_id}/members")
def class_members(classroom_id: UUID, user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise HTTPException(status_code=404, detail="Classe introuvable.")
    rows = db.execute(select(User, ClassDelegate.id).join(ClassEnrollment, ClassEnrollment.user_id == User.id)
        .outerjoin(ClassDelegate, (ClassDelegate.user_id == User.id) & (ClassDelegate.classroom_id == classroom_id))
        .where(ClassEnrollment.classroom_id == classroom_id).order_by(User.username)).all()
    return [{"id": str(member.id), "username": member.username, "handle": member.handle, "delegate": delegate_id is not None} for member, delegate_id in rows]


@router.post("/admin/classes/{classroom_id}/delegates", status_code=201)
def appoint_delegate(classroom_id: UUID, payload: DelegateInput, user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    classroom = db.get(Classroom, classroom_id)
    target = db.get(User, payload.user_id)
    if classroom is None or target is None:
        raise HTTPException(status_code=404, detail="Classe ou élève introuvable.")
    enrolled = db.scalar(select(ClassEnrollment.id).where(ClassEnrollment.classroom_id == classroom_id, ClassEnrollment.user_id == target.id))
    if not enrolled or target.account_type != "student" or target.verification_status != "verified":
        raise HTTPException(status_code=409, detail="Le délégué doit être un élève vérifié et membre de cette classe.")
    if db.scalar(select(ClassDelegate.id).where(ClassDelegate.classroom_id == classroom_id, ClassDelegate.user_id == target.id)):
        return {"appointed": True, "user_id": str(target.id)}
    db.add(ClassDelegate(classroom_id=classroom_id, user_id=target.id, assigned_by=user.id))
    db.commit()
    return {"appointed": True, "user_id": str(target.id)}


@router.delete("/admin/classes/{classroom_id}/delegates/{user_id}")
def remove_delegate(classroom_id: UUID, user_id: UUID, user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    item = db.scalar(select(ClassDelegate).where(ClassDelegate.classroom_id == classroom_id, ClassDelegate.user_id == user_id))
    if item is not None:
        db.delete(item)
        db.commit()
    return {"removed": True}


def class_access(classroom_id: UUID, user: User, db: Session) -> bool:
    return db.scalar(select(ClassEnrollment.id).where(
        ClassEnrollment.classroom_id == classroom_id, ClassEnrollment.user_id == user.id,
    )) is not None


@router.get("/classes/{classroom_id}/messages")
def class_messages(classroom_id: UUID, user: User = VERIFIED, db: Session = DB):
    if not class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux élèves de cette classe.")
    rows = db.scalars(select(ClassMessage).where(ClassMessage.classroom_id == classroom_id, ClassMessage.deleted_at.is_(None)).order_by(ClassMessage.created_at).limit(200)).all()
    return [{"id": str(row.id), "author_id": str(row.author_user_id), "content": row.content, "created_at": row.created_at.isoformat()} for row in rows]


@router.post("/classes/{classroom_id}/messages", status_code=201)
def send_class_message(classroom_id: UUID, payload: ClassMessageInput, user: User = VERIFIED, db: Session = DB):
    if not class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux élèves de cette classe.")
    row = ClassMessage(classroom_id=classroom_id, author_user_id=user.id, content=payload.content.strip())
    db.add(row)
    db.commit()
    return {"id": str(row.id), "content": row.content, "created_at": row.created_at.isoformat()}


@router.delete("/classes/{classroom_id}/messages/{message_id}")
def delete_class_message(classroom_id: UUID, message_id: UUID, user: User = VERIFIED, db: Session = DB):
    if not class_access(classroom_id, user, db):
        raise HTTPException(status_code=403, detail="Accès réservé aux élèves de cette classe.")
    delegate = db.scalar(select(ClassDelegate.id).where(ClassDelegate.classroom_id == classroom_id, ClassDelegate.user_id == user.id))
    row = db.get(ClassMessage, message_id)
    if row is None or row.classroom_id != classroom_id:
        raise HTTPException(status_code=404, detail="Message introuvable.")
    if row.author_user_id != user.id and delegate is None:
        raise HTTPException(status_code=403, detail="Seuls l'auteur et les délégués peuvent modérer ce message.")
    row.deleted_at = datetime.now(UTC)
    db.commit()
    return {"deleted": True}


@router.post("/servers/{server_id}/boost", status_code=201)
def boost_server(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(Server, server_id) is None or db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Tu dois être membre du serveur pour le booster.")
    item = db.scalar(select(ServerBoost).where(ServerBoost.server_id == server_id, ServerBoost.user_id == user.id))
    if item is None:
        item = ServerBoost(server_id=server_id, user_id=user.id)
        db.add(item)
    else:
        item.active = True
    db.commit()
    count = db.scalar(select(func.coalesce(func.sum(ServerBoost.quantity), 0)).where(ServerBoost.server_id == server_id, ServerBoost.active.is_(True)))
    return {"boosted": True, "server_role": "Booster", "badge": "Serveur boosté", "boost_count": int(count or 0)}


@router.delete("/servers/{server_id}/boost")
def unboost_server(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    item = db.scalar(select(ServerBoost).where(ServerBoost.server_id == server_id, ServerBoost.user_id == user.id, ServerBoost.active.is_(True)))
    if item is not None:
        item.active = False
        db.commit()
    return {"boosted": False}


@router.get("/servers/{server_id}/boosts")
def server_boosts(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    rows = db.execute(select(ServerBoost, User).join(User, User.id == ServerBoost.user_id).where(ServerBoost.server_id == server_id, ServerBoost.active.is_(True))).all()
    return {"count": sum(item.quantity for item, _ in rows), "boosters": [{"username": member.username, "handle": member.handle, "is_me": member.id == user.id, "quantity": item.quantity} for item, member in rows]}


@router.get("/premium/plans")
def premium_plans():
    return [{"id": key, **value} for key, value in PLANS.items()]


@router.get("/premium/me")
def premium_status(user: User = VERIFIED, db: Session = DB):
    row = db.scalar(select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.created_at.desc()))
    return {"active": active_premium(user.id, db), "subscription": None if row is None else {"plan": row.plan, "status": row.status, "expires_at": row.expires_at.isoformat() if row.expires_at else None}}


@router.post("/premium/appointments", status_code=201)
def request_appointment(payload: AppointmentInput, user: User = VERIFIED, db: Session = DB):
    if payload.plan not in PLANS:
        raise HTTPException(status_code=422, detail="Formule inconnue.")
    now = datetime.now(UTC)
    pending = db.scalar(
        select(Subscription.id).where(
            Subscription.user_id == user.id,
            or_(
                Subscription.status == "pending_payment",
                and_(
                    Subscription.status == "active",
                    or_(Subscription.expires_at.is_(None), Subscription.expires_at > now),
                ),
            ),
        )
    )
    if pending:
        raise HTTPException(status_code=409, detail="Tu as déjà un abonnement actif ou une demande en attente.")
    sub = Subscription(user_id=user.id, plan=payload.plan, status="pending_payment")
    db.add(sub)
    db.flush()
    appointment = CashAppointment(user_id=user.id, subscription_id=sub.id, preferred_at=payload.preferred_at)
    db.add(appointment)
    db.commit()
    return {"appointment_id": str(appointment.id), "status": appointment.status, "payment_status": appointment.payment_status, "message": "Demande reçue. Le rendez-vous devra être confirmé par un responsable AGORA. Aucun abonnement n'est activé pour le moment."}


@router.get("/premium/appointments")
def my_appointments(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(CashAppointment).where(CashAppointment.user_id == user.id).order_by(CashAppointment.created_at.desc()).limit(30)).all()
    return [{"id": str(row.id), "status": row.status, "payment_status": row.payment_status, "preferred_at": row.preferred_at.isoformat() if row.preferred_at else None, "staff_note": row.staff_note} for row in rows]


@router.get("/admin/premium/appointments")
def admin_appointments(user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    rows = db.execute(select(CashAppointment, User, Subscription).join(User, User.id == CashAppointment.user_id).join(Subscription, Subscription.id == CashAppointment.subscription_id).order_by(CashAppointment.created_at.desc()).limit(200)).all()
    return [{"id": str(item.id), "username": member.username, "handle": member.handle, "plan": sub.plan, "status": item.status, "payment_status": item.payment_status, "preferred_at": item.preferred_at.isoformat() if item.preferred_at else None} for item, member, sub in rows]


@router.patch("/admin/premium/appointments/{appointment_id}")
def decide_appointment(appointment_id: UUID, payload: AppointmentDecision, user: User = VERIFIED, db: Session = DB):
    is_admin(user, db)
    item = db.get(CashAppointment, appointment_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Rendez-vous introuvable.")
    sub = db.get(Subscription, item.subscription_id)
    if item.status in {"completed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Ce rendez-vous est déjà clôturé.")
    if payload.status == "confirmed" and item.status != "requested":
        raise HTTPException(status_code=409, detail="Seule une demande en attente peut être confirmée.")
    if payload.status == "completed" and item.status != "confirmed":
        raise HTTPException(status_code=409, detail="Le rendez-vous doit être confirmé avant d'être terminé.")
    if payload.payment_received and payload.status != "completed":
        raise HTTPException(status_code=422, detail="Le paiement ne peut être confirmé qu'à la fin du rendez-vous.")
    if payload.status == "completed" and not payload.payment_received and item.payment_status != "paid":
        raise HTTPException(status_code=422, detail="Le rendez-vous ne peut être terminé qu'après confirmation du paiement.")
    item.status = payload.status
    item.staff_note = payload.staff_note.strip()
    if payload.status == "confirmed":
        item.confirmed_at = datetime.now(UTC)
    if payload.payment_received:
        item.payment_status = "paid"
        sub.status = "active"
        sub.starts_at = datetime.now(UTC)
        sub.expires_at = sub.starts_at + timedelta(days=PLANS[sub.plan]["duration_days"])
    elif payload.status == "cancelled":
        sub.status = "cancelled"
    db.commit()
    return {"updated": True, "status": item.status, "payment_status": item.payment_status, "subscription_status": sub.status}


@router.put("/profile/appearance")
def update_appearance(payload: AppearanceInput, user: User = VERIFIED, db: Session = DB):
    if not active_premium(user.id, db):
        raise HTTPException(status_code=403, detail="La personnalisation avancée est réservée à AGORA Plus.")
    item = db.get(ProfileAppearance, user.id)
    if item is None:
        item = ProfileAppearance(user_id=user.id)
        db.add(item)
    item.accent_color = payload.accent_color
    item.background_color = payload.background_color
    item.text_color = payload.text_color
    db.commit()
    return {"updated": True, "accent_color": item.accent_color, "background_color": item.background_color, "text_color": item.text_color}


@router.get("/profile/appearance")
def get_appearance(user: User = VERIFIED, db: Session = DB):
    item = db.get(ProfileAppearance, user.id)
    return {"premium": active_premium(user.id, db), "accent_color": item.accent_color if item else "#8275d8", "background_color": item.background_color if item else "#17171c", "text_color": item.text_color if item else "#ececf0"}


@router.post("/servers/{server_id}/word-filters", status_code=201)
def add_word_filter(server_id: UUID, payload: WordInput, user: User = VERIFIED, db: Session = DB):
    member = db.get(ServerMember, (server_id, user.id))
    if member is None or member.role not in {"owner", "admin", "moderator"}:
        raise HTTPException(status_code=403, detail="Gestion réservée au propriétaire et aux modérateurs du serveur.")
    word = payload.word.strip()
    normalized = word.casefold()
    if db.scalar(select(ServerWordFilter.id).where(ServerWordFilter.server_id == server_id, ServerWordFilter.normalized_word == normalized)):
        raise HTTPException(status_code=409, detail="Ce mot est déjà filtré.")
    item = ServerWordFilter(server_id=server_id, word=word, normalized_word=normalized, created_by=user.id)
    db.add(item)
    db.commit()
    return {"id": str(item.id), "word": item.word}


@router.get("/servers/{server_id}/word-filters")
def list_word_filters(server_id: UUID, user: User = VERIFIED, db: Session = DB):
    if db.get(ServerMember, (server_id, user.id)) is None:
        raise HTTPException(status_code=403, detail="Accès réservé aux membres du serveur.")
    rows = db.scalars(select(ServerWordFilter).where(ServerWordFilter.server_id == server_id).order_by(ServerWordFilter.word)).all()
    return [{"id": str(row.id), "word": row.word} for row in rows]


@router.delete("/servers/{server_id}/word-filters/{filter_id}")
def remove_word_filter(server_id: UUID, filter_id: UUID, user: User = VERIFIED, db: Session = DB):
    member = db.get(ServerMember, (server_id, user.id))
    if member is None or member.role not in {"owner", "admin", "moderator"}:
        raise HTTPException(status_code=403, detail="Gestion réservée au propriétaire et aux modérateurs du serveur.")
    item = db.get(ServerWordFilter, filter_id)
    if item is None or item.server_id != server_id:
        raise HTTPException(status_code=404, detail="Filtre introuvable.")
    db.delete(item)
    db.commit()
    return {"deleted": True}


@router.get("/resources")
def list_resources(user: User = VERIFIED, db: Session = DB):
    rows = db.scalars(select(StudyResource).order_by(StudyResource.created_at.desc()).limit(200)).all()
    return [{"id": str(row.id), "title": row.title, "subject": row.subject, "grade": row.grade, "description": row.description, "url": row.resource_url} for row in rows]


@router.post("/resources", status_code=201)
def create_resource(payload: ResourceInput, user: User = VERIFIED, db: Session = DB):
    if not payload.resource_url.startswith("https://"):
        raise HTTPException(status_code=422, detail="Le lien de la ressource doit utiliser HTTPS.")
    row = StudyResource(author_user_id=user.id, title=payload.title.strip(), subject=payload.subject.strip(), grade=payload.grade.strip(), description=payload.description.strip(), resource_url=payload.resource_url)
    db.add(row)
    db.commit()
    return {"id": str(row.id), "title": row.title}


@router.post("/profile/animated-assets/{kind}", status_code=201)
async def upload_animated_asset(kind: str, file: UploadFile = File(...), user: User = VERIFIED, db: Session = DB):  # noqa: B008
    if kind not in {"avatar", "banner"}:
        raise HTTPException(status_code=422, detail="Type d'image animé invalide.")
    if not active_premium(user.id, db):
        raise HTTPException(status_code=403, detail="Les images animées sont réservées à AGORA Plus.")
    data = await file.read(8 * 1024 * 1024 + 1)
    if not data or len(data) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Le GIF doit peser au maximum 8 Mo.")
    data = sanitize_animated_gif(data)
    root = settings.attachment_dir.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root, 0o700)
    key = secrets.token_hex(32)
    destination = root / key
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stored:
        stored.write(data)
    attachment = Attachment(id=uuid4(), uploader_id=user.id, filename=f"{kind}.gif", storage_key=key,
        mime_type="image/gif", byte_size=len(data), sha256=hashlib.sha256(data).hexdigest())
    item = db.get(ProfileAppearance, user.id)
    if item is None:
        item = ProfileAppearance(user_id=user.id)
        db.add(item)
    previous_key = item.avatar_gif_key if kind == "avatar" else item.banner_gif_key
    if kind == "avatar":
        item.avatar_gif_key = key
    else:
        item.banner_gif_key = key
    db.add(attachment)
    try:
        db.commit()
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise
    if previous_key:
        old = db.scalar(select(Attachment).where(Attachment.storage_key == previous_key))
        if old:
            (root / old.storage_key).unlink(missing_ok=True)
            db.delete(old)
            db.commit()
    return {"uploaded": True, "url": f"/api/v1/features/profile/animated-assets/{kind}"}


@router.get("/profile/animated-assets/{kind}")
def get_animated_asset(kind: str, user: User = VERIFIED, db: Session = DB):
    if kind not in {"avatar", "banner"}:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    item = db.get(ProfileAppearance, user.id)
    key = item.avatar_gif_key if item and kind == "avatar" else item.banner_gif_key if item else None
    if not key:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    attachment = db.scalar(select(Attachment).where(Attachment.storage_key == key, Attachment.uploader_id == user.id))
    if attachment is None:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    root = settings.attachment_dir.resolve()
    path = (root / key).resolve()
    if path.parent != root or not path.is_file():
        raise HTTPException(status_code=404, detail="Image introuvable.")
    return FileResponse(path, media_type="image/gif", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

@router.get("/profiles/{handle}/animated-assets/{kind}")
def get_profile_animated_asset(handle: str, kind: str, user: User = VERIFIED, db: Session = DB):
    if kind not in {"avatar", "banner"}:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    target = db.scalar(select(User).where(User.handle == handle.lower()))
    if target is None:
        raise HTTPException(status_code=404, detail="Profil introuvable.")
    item = db.get(ProfileAppearance, target.id)
    key = item.avatar_gif_key if item and kind == "avatar" else item.banner_gif_key if item else None
    if not key:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    attachment = db.scalar(select(Attachment).where(Attachment.storage_key == key, Attachment.uploader_id == target.id))
    if attachment is None:
        raise HTTPException(status_code=404, detail="Image introuvable.")
    root = settings.attachment_dir.resolve()
    path = (root / key).resolve()
    if path.parent != root or not path.is_file():
        raise HTTPException(status_code=404, detail="Image introuvable.")
    return FileResponse(path, media_type="image/gif", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

