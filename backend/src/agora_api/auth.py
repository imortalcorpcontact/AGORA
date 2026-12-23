from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from agora_api.database import get_db
from agora_api.file_validation import FileValidationError, validate_image
from agora_api.models import (
    DeletedAccountRecord,
    EmailAction,
    LoginAttempt,
    LoginChallenge,
    PlatformRole,
    PlatformSetting,
    Server,
    ServerMember,
    SchoolCardEvidence,
    TwoFactorSecret,
    User,
    UserCharterAcceptance,
    UserSanction,
    UserSession,
)
from agora_api.settings import settings

router = APIRouter(prefix="/auth", tags=["authentication"])
DB = Depends(get_db)
SCHOOL_CARD_UPLOAD = File(...)


def _password_hash(password: str, salt: bytes | None = None) -> str:
    actual_salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), actual_salt, 310_000)
    return f"pbkdf2_sha256\u0024310000\u0024{actual_salt.hex()}\u0024{digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256" or int(rounds) != 310_000:
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


class RegisterInput(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    username: str = Field(min_length=2, max_length=40)
    handle: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    account_type: str
    requested_role: str | None = None
    classroom_id: UUID | None = None
    password: str = Field(min_length=12, max_length=128)


class LoginInput(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=1, max_length=128)


CHARTER_VERSION = "2026-12-20"


class CharterAcceptanceInput(BaseModel):
    version: str = Field(min_length=1, max_length=32)


def current_user(request: Request, authorization: str | None = Header(default=None), db: Session = DB) -> User:
    from agora_api.workspace import assert_ip_allowed
    assert_ip_allowed(request, db)
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentification requise.")
    token = authorization.removeprefix("Bearer ").strip()
    if len(token) < 32 or len(token) > 512:
        raise HTTPException(status_code=401, detail="Session invalide.")
    digest = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(UTC)
    row = db.execute(
        select(UserSession, User).join(User, User.id == UserSession.user_id).where(
            UserSession.token_hash == digest, UserSession.revoked_at.is_(None), UserSession.expires_at > now
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=401, detail="Session invalide ou expirée.")
    user = row[1]
    if user.account_type not in {"student", "teacher"}:
        raise HTTPException(status_code=403, detail="Type de compte non autorisé.")
    return user


CURRENT_USER_DEPENDENCY = Depends(current_user)


def require_verified(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB) -> User:
    if user.verification_status != "verified":
        raise HTTPException(status_code=403, detail="Compte en attente de vérification.")
    now = datetime.now(UTC)
    expired_bans = db.scalars(select(UserSanction).where(
        UserSanction.target_user_id == user.id,
        UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
        UserSanction.revoked_at.is_(None), UserSanction.expires_at.is_not(None),
        UserSanction.expires_at <= now,
    )).all()
    if expired_bans:
        from agora_api.workspace import restore_memberships
        for expired in expired_bans:
            restore_memberships(user.id, expired, db)
        db.commit()
    maintenance = db.get(PlatformSetting, "maintenance")
    if maintenance is not None and maintenance.value == "true":
        staff_roles = platform_roles(user.id, db)
        if not staff_roles.intersection({"moderator", "admin", "founder"}):
            raise HTTPException(status_code=503, detail="AGORA est temporairement en maintenance.")
    active_ban = db.scalar(select(UserSanction.id).where(
        UserSanction.target_user_id == user.id,
        UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
        UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    ))
    if active_ban is not None:
        raise HTTPException(status_code=403, detail="Ton compte est suspendu. Contacte l'assistance AGORA.")
    # Keep every verified, non-suspended account in the configured official help server.
    help_setting = db.get(PlatformSetting, "official_help_server_id")
    if help_setting is not None and help_setting.value:
        try:
            help_server_id = UUID(help_setting.value)
        except ValueError:
            help_server_id = None
        if help_server_id is not None and db.get(Server, help_server_id) is not None:
            if db.get(ServerMember, (help_server_id, user.id)) is None:
                db.add(ServerMember(server_id=help_server_id, user_id=user.id, role="member"))
                db.commit()
    return user


VERIFIED_USER_DEPENDENCY = Depends(require_verified)


def platform_roles(user_id, db: Session) -> set[str]:
    return set(db.scalars(select(PlatformRole.role).where(PlatformRole.user_id == user_id)).all())


def require_staff(user: User, db: Session) -> set[str]:
    if user.verification_status != "verified":
        raise HTTPException(status_code=403, detail="Accès réservé aux comptes vérifiés.")
    roles = platform_roles(user.id, db)
    if not roles.intersection({"moderator", "admin", "founder"}):
        raise HTTPException(status_code=403, detail="Accès réservé à l'équipe AGORA.")
    now = datetime.now(UTC)
    active_ban = db.scalar(select(UserSanction.id).where(
        UserSanction.target_user_id == user.id,
        UserSanction.sanction_type.in_({"temporary_ban", "permanent_ban"}),
        UserSanction.revoked_at.is_(None),
        (UserSanction.expires_at.is_(None)) | (UserSanction.expires_at > now),
    ))
    if active_ban is not None:
        raise HTTPException(status_code=403, detail="Compte suspendu : accès au personnel désactivé.")
    return roles


@router.post("/register", status_code=201)
def register(payload: RegisterInput, request: Request, db: Session = DB) -> dict[str, str]:
    if payload.account_type not in {"student", "teacher"}:
        raise HTTPException(status_code=422, detail="Type de compte invalide.")
    if payload.account_type == "teacher" and payload.requested_role not in {"teacher", "cpe", "school_admin", "school_staff", "parent"}:
        raise HTTPException(status_code=422, detail="Choisis une fonction scolaire valide.")
    if payload.account_type == "student" and payload.requested_role is not None:
        raise HTTPException(status_code=422, detail="Un compte élève ne peut pas demander un rôle du personnel.")
    email = payload.email.strip().lower()
    from agora_api.workspace import client_ip
    peer_ip = client_ip(request) or "unknown"
    registration_fingerprint = hashlib.sha256(
        f"register\\0{email}\\0{peer_ip}".encode()
    ).hexdigest()
    now = datetime.now(UTC)
    registration_window = now - timedelta(hours=1)
    registration_attempts = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.fingerprint == registration_fingerprint,
            LoginAttempt.attempted_at >= registration_window,
        )
    ) or 0
    if registration_attempts >= 5:
        oldest = db.scalar(
            select(LoginAttempt.attempted_at)
            .where(
                LoginAttempt.fingerprint == registration_fingerprint,
                LoginAttempt.attempted_at >= registration_window,
            )
            .order_by(LoginAttempt.attempted_at.asc())
            .limit(1)
        )
        if oldest is not None and oldest.tzinfo is None:
            oldest = oldest.replace(tzinfo=UTC)
        retry_after = max(1, int((oldest + timedelta(hours=1) - now).total_seconds())) if oldest else 60
        raise HTTPException(
            status_code=429,
            detail="Trop de demandes de création de compte pour cette adresse. Réessaie plus tard.",
            headers={"Retry-After": str(retry_after)},
        )
    if registration_attempts == 0:
        db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < now - timedelta(days=1)))
    db.add(LoginAttempt(fingerprint=registration_fingerprint, attempted_at=now))
    db.commit()
    email_fingerprint = "sha256:" + hashlib.sha256(email.encode()).hexdigest()
    if db.scalar(select(DeletedAccountRecord.id).where(DeletedAccountRecord.former_email == email_fingerprint)) is not None:
        raise HTTPException(status_code=409, detail="Cette adresse est associée à un compte supprimé et ne peut pas être réutilisée.")
    handle = payload.handle.lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(status_code=422, detail="Adresse e-mail invalide.")
    existing_email = db.scalar(select(User).where(User.email == email))
    existing_handle = db.scalar(select(User).where(User.handle == handle))
    evidence_storage_key = None

    if existing_email is not None or existing_handle is not None:
        can_reapply = (
            existing_email is not None
            and existing_email.verification_status == "rejected"
            and (existing_handle is None or existing_handle.id == existing_email.id)
            and _verify_password(payload.password, existing_email.password_hash)
        )
        if not can_reapply:
            raise HTTPException(status_code=409, detail="Adresse e-mail ou identifiant déjà utilisé.")

        # A rejected applicant can submit a fresh request only by proving
        # possession of the existing account password.
        user = existing_email
        user.username = payload.username.strip()
        user.handle = handle
        user.account_type = payload.account_type
        user.requested_role = payload.requested_role
        user.verification_status = "pending"
        user.email_verified_at = None
        now = datetime.now(UTC)

        for session in db.scalars(select(UserSession).where(
            UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
        )).all():
            session.revoked_at = now
        for challenge in db.scalars(select(LoginChallenge).where(
            LoginChallenge.user_id == user.id, LoginChallenge.used_at.is_(None)
        )).all():
            challenge.used_at = now
        for action in db.scalars(select(EmailAction).where(
            EmailAction.user_id == user.id, EmailAction.used_at.is_(None)
        )).all():
            action.used_at = now

        evidence = db.scalar(select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == user.id))
        if evidence is not None:
            evidence_storage_key = evidence.storage_key
            db.delete(evidence)
    else:
        user = User(
            id=uuid4(), email=email, username=payload.username.strip(), handle=handle,
            account_type=payload.account_type, requested_role=payload.requested_role, verification_status="pending",
            password_hash=_password_hash(payload.password),
        )
        db.add(user)
        db.flush()

    if payload.classroom_id is not None:
        from agora_api.features import ClassEnrollment, Classroom
        classroom = db.get(Classroom, payload.classroom_id)
        if classroom is None:
            raise HTTPException(status_code=422, detail="Classe inconnue.")
        enrollment = db.scalar(select(ClassEnrollment).where(
            ClassEnrollment.user_id == user.id,
            ClassEnrollment.school_year == classroom.school_year,
        ))
        if enrollment is None:
            db.add(ClassEnrollment(classroom_id=classroom.id, user_id=user.id, school_year=classroom.school_year))
        else:
            enrollment.classroom_id = classroom.id

    from agora_api.account_security import send_action
    send_action(db, user, "verify")
    db.commit()
    if evidence_storage_key:
        (settings.school_card_dir.resolve() / evidence_storage_key).unlink(missing_ok=True)
    message = (
        "Nouvelle demande envoyée. Vérifie ton adresse e-mail ; ton dossier sera réexaminé."
        if existing_email is not None
        else "Compte créé. La vérification est nécessaire avant l'accès à la communauté."
    )
    return {"id": str(user.id), "verification_status": "pending", "message": message}


def _school_card_image_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.post("/school-card", status_code=201)
async def upload_school_card(
    file: UploadFile = SCHOOL_CARD_UPLOAD,
    user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
) -> dict[str, object]:
    if user.account_type != "student":
        raise HTTPException(status_code=403, detail="Seuls les comptes élèves peuvent envoyer une carte scolaire.")
    if user.verification_status != "pending":
        raise HTTPException(status_code=409, detail="La vérification de ce compte est déjà terminée.")

    max_size = 20 * 1024 * 1024
    data = await file.read(max_size + 1)
    if not data or len(data) > max_size:
        raise HTTPException(status_code=413, detail="La carte doit peser au maximum 20 Mo.")
    mime_type = _school_card_image_type(data)
    try:
        validate_image(data, mime_type)
    except FileValidationError as exc:
        raise HTTPException(status_code=415, detail="Image invalide.") from exc
    if mime_type is None:
        raise HTTPException(status_code=415, detail="Format refusé : utilise une image JPEG, PNG ou WebP.")
    root = settings.school_card_dir.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root, 0o700)
    suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}[mime_type]
    storage_key = secrets.token_hex(32) + suffix
    destination = root / storage_key
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stored_file:
        stored_file.write(data)

    previous = db.scalar(
        select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == user.id)
    )
    evidence = SchoolCardEvidence(
        id=uuid4(),
        user_id=user.id,
        storage_key=storage_key,
        mime_type=mime_type,
        byte_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    if previous is not None:
        db.delete(previous)
    db.add(evidence)
    try:
        db.commit()
    except Exception:
        db.rollback()
        destination.unlink(missing_ok=True)
        raise

    if previous is not None:
        (root / previous.storage_key).unlink(missing_ok=True)

    return {
        "uploaded": True,
        "message": "Carte reçue. Elle sera consultée uniquement par les administrateurs chargés des vérifications.",
    }


def _login_attempt_key(email: str, request: Request) -> str:
    # Store only a one-way fingerprint of the normalized email and direct peer IP.
    from agora_api.workspace import client_ip
    peer_ip = client_ip(request) or "unknown"
    material = f"{email.strip().lower()}\\0{peer_ip}".encode()
    return hashlib.sha256(material).hexdigest()


@router.post("/login")
def login(payload: LoginInput, request: Request, db: Session = DB) -> dict[str, str]:
    from agora_api.workspace import assert_ip_allowed
    assert_ip_allowed(request, db)
    now = datetime.now(UTC)
    email = payload.email.strip().lower()
    attempt_key = _login_attempt_key(email, request)
    window_start = now - timedelta(minutes=15)
    attempts = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.fingerprint == attempt_key,
            LoginAttempt.attempted_at >= window_start,
        )
    ) or 0
    if attempts >= 5:
        oldest = db.scalar(
            select(LoginAttempt.attempted_at)
            .where(LoginAttempt.fingerprint == attempt_key, LoginAttempt.attempted_at >= window_start)
            .order_by(LoginAttempt.attempted_at.asc())
            .limit(1)
        )
        if oldest is not None and oldest.tzinfo is None:
            oldest = oldest.replace(tzinfo=UTC)
        retry_after = max(1, int((oldest + timedelta(minutes=15) - now).total_seconds())) if oldest else 60
        raise HTTPException(
            status_code=429,
            detail="Trop de tentatives de connexion. Réessaie dans quelques minutes.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not _verify_password(payload.password, user.password_hash):
        if attempts == 0:
            db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < now - timedelta(days=1)))
        db.add(LoginAttempt(fingerprint=attempt_key, attempted_at=now))
        db.commit()
        raise HTTPException(status_code=401, detail="Identifiants incorrects.")
    db.execute(delete(LoginAttempt).where(LoginAttempt.fingerprint == attempt_key))
    if user.account_type not in {"student", "teacher"}:
        raise HTTPException(status_code=403, detail="Type de compte non autorisé.")
    if user.verification_status == "rejected":
        raise HTTPException(status_code=403, detail="La vérification de ce compte a été refusée. Pour refaire une demande, choisis « Créer un compte » et utilise ton adresse e-mail et ton mot de passe précédents.")
    two_factor = db.get(TwoFactorSecret, user.id)
    if two_factor is not None and two_factor.enabled:
        challenge_token = secrets.token_urlsafe(40)
        db.add(LoginChallenge(
            id=uuid4(),
            user_id=user.id,
            token_hash=hashlib.sha256(challenge_token.encode()).hexdigest(),
            expires_at=datetime.now(UTC) + timedelta(minutes=5),
        ))
        db.commit()
        return {"requires_2fa": "true", "challenge_token": challenge_token}
    token = secrets.token_urlsafe(48)
    db.add(UserSession(
        id=uuid4(), user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=datetime.now(UTC) + timedelta(days=14),
    ))
    db.commit()
    return {"access_token": token, "token_type": "bearer", "expires_in": str(14 * 24 * 3600), "verification_status": user.verification_status}


@router.get("/me")
def me(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB) -> dict[str, object]:
    return {"id": str(user.id), "email": user.email, "username": user.username, "handle": user.handle,
            "account_type": user.account_type, "verification_status": user.verification_status,
            "platform_roles": sorted(platform_roles(user.id, db))}


@router.get("/charter/status")
def charter_status(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB) -> dict[str, object]:
    acceptance = db.get(UserCharterAcceptance, user.id)
    return {
        "accepted": acceptance is not None and acceptance.version == CHARTER_VERSION,
        "version": CHARTER_VERSION,
    }


@router.post("/charter/accept")
def accept_charter(
    payload: CharterAcceptanceInput,
    user: User = CURRENT_USER_DEPENDENCY,
    db: Session = DB,
) -> dict[str, object]:
    if payload.version != CHARTER_VERSION:
        raise HTTPException(status_code=409, detail="La charte a changé. Recharge la page pour lire la version actuelle.")
    acceptance = db.get(UserCharterAcceptance, user.id)
    if acceptance is None:
        acceptance = UserCharterAcceptance(user_id=user.id, version=CHARTER_VERSION, accepted_at=datetime.now(UTC))
        db.add(acceptance)
    else:
        acceptance.version = CHARTER_VERSION
        acceptance.accepted_at = datetime.now(UTC)
    db.commit()
    return {"accepted": True, "version": CHARTER_VERSION}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None), user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    token = authorization.removeprefix("Bearer ").strip() if authorization else ""
    digest = hashlib.sha256(token.encode()).hexdigest()
    session = db.scalar(select(UserSession).where(UserSession.token_hash == digest, UserSession.user_id == user.id))
    if session:
        session.revoked_at = datetime.now(UTC)
        db.commit()
    return {"status": "logged_out"}


@router.post("/verification/{user_id}")
def set_verification(user_id: str, status: str, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(user, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Seuls les administrateurs peuvent valider les comptes.")
    if status not in {"verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Statut invalide.")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    target_roles = platform_roles(target.id, db)
    is_founder = "founder" in target_roles
    if status == "verified":
        if target.email_verified_at is None and not is_founder:
            raise HTTPException(status_code=409, detail="Adresse e-mail à vérifier avant validation du compte.")
        if target.account_type not in {"student", "teacher"} and not is_founder:
            raise HTTPException(status_code=409, detail="Type de compte non autorisé.")
        if target.account_type == "student" and not is_founder:
            evidence = db.scalar(
                select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == target.id)
            )
            if evidence is None:
                raise HTTPException(status_code=409, detail="Carte scolaire manquante : validation impossible.")
            from agora_api.features import ClassEnrollment, Classroom
            enrollment = db.scalar(
                select(ClassEnrollment)
                .where(ClassEnrollment.user_id == target.id)
                .order_by(ClassEnrollment.created_at.desc())
            )
            if enrollment is None:
                raise HTTPException(status_code=409, detail="L'élève doit sélectionner sa classe et son établissement avant validation.")
            classroom = db.get(Classroom, enrollment.classroom_id)
            if classroom is None:
                raise HTTPException(status_code=409, detail="Établissement de l'élève introuvable.")
            target.school_establishment = classroom.establishment
    evidence = db.scalar(
        select(SchoolCardEvidence).where(SchoolCardEvidence.user_id == target.id)
    )
    storage_key = evidence.storage_key if evidence is not None else None
    if evidence is not None:
        db.delete(evidence)
    target.verification_status = status
    if (
        status == "verified"
        and target.account_type == "teacher"
        and target.requested_role in {"teacher", "cpe", "school_admin", "school_staff", "parent"}
        and target.requested_role not in platform_roles(target.id, db)
    ):
        db.add(PlatformRole(user_id=target.id, role=target.requested_role))
    db.commit()
    if storage_key:
        (settings.school_card_dir.resolve() / storage_key).unlink(missing_ok=True)
    return {"user_id": str(target.id), "verification_status": status, "school_card_deleted": bool(storage_key)}
