from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import smtplib
import time
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from urllib.parse import quote
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from agora_api.auth import _password_hash, _verify_password, current_user
from agora_api.database import get_db
from agora_api.models import (
    EmailAction,
    LoginAttempt,
    LoginChallenge,
    TwoFactorSecret,
    User,
    UserSession,
)
from agora_api.settings import settings

router = APIRouter(tags=["account-security"])
DB = Depends(get_db)
CURRENT = Depends(current_user)


def _fernet() -> Fernet:
    key = settings.two_factor_encryption_key
    if key:
        try:
            return Fernet(key.encode())
        except (ValueError, TypeError):
            raise HTTPException(status_code=503, detail="Clé de chiffrement 2FA invalide.") from None

    # Keep installations working without a second secret to provision. The setup
    # secret must remain stable: changing it would make existing TOTP secrets unreadable.
    if len(settings.setup_secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="Configure AGORA_TWO_FACTOR_ENCRYPTION_KEY ou un AGORA_SETUP_SECRET d'au moins 32 caractères.",
        )
    derived_key = base64.urlsafe_b64encode(
        hashlib.sha256(b"agora/totp-encryption/v1\\0" + settings.setup_secret.encode()).digest()
    )
    return Fernet(derived_key)


def _send_email(recipient: str, subject: str, body: str) -> None:
    if not settings.smtp_host:
        if settings.env == "development":
            return
        raise HTTPException(status_code=503, detail="Service e-mail non configuré.")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.smtp_from, recipient, subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


def _is_expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value <= datetime.now(UTC)


def send_action(db: Session, user: User, action: str) -> None:
    token = secrets.token_urlsafe(40)
    db.add(EmailAction(id=uuid4(), user_id=user.id, action=action,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=datetime.now(UTC) + timedelta(hours=1)))
    db.flush()
    path = "verify-email" if action == "verify" else "reset-password"
    url = f"{settings.public_web_url}/{path}?token={quote(token)}"
    subject = "Vérifie ton adresse e-mail AGORA" if action == "verify" else "Réinitialisation du mot de passe AGORA"
    _send_email(user.email, subject, f"Bonjour {user.username},\n\nUtilise ce lien valable une heure :\n{url}\n\nSi tu n'es pas à l'origine de cette demande, ignore ce message.")


def _totp(secret: bytes, timestamp: int | None = None) -> str:
    counter = int((timestamp if timestamp is not None else time.time()) // 30)
    digest = hmac.new(secret, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 15
    value = (int.from_bytes(digest[offset:offset + 4], "big") & 0x7fffffff) % 1_000_000
    return f"{value:06d}"


def _verify_totp(secret: bytes, code: str) -> bool:
    return any(hmac.compare_digest(_totp(secret, int(time.time()) + shift * 30), code) for shift in (-1, 0, 1))

def _totp_attempt_fingerprint(user_id, action: str) -> str:
    return hashlib.sha256(f"totp-{action}\\0{user_id}".encode()).hexdigest()


def _check_totp_attempt_limit(db: Session, user_id, action: str) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    fingerprint = _totp_attempt_fingerprint(user_id, action)
    window_start = now - timedelta(minutes=5)
    attempts = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.fingerprint == fingerprint,
            LoginAttempt.attempted_at >= window_start,
        )
    ) or 0
    if attempts >= 5:
        raise HTTPException(
            status_code=429,
            detail="Trop de codes incorrects. Réessaie dans cinq minutes.",
            headers={"Retry-After": "300"},
        )
    return fingerprint, now


def _record_bad_totp_attempt(db: Session, fingerprint: str, now: datetime) -> None:
    db.add(LoginAttempt(fingerprint=fingerprint, attempted_at=now))
    db.commit()




class EmailInput(BaseModel):
    email: str = Field(min_length=5, max_length=320)


class TokenInput(BaseModel):
    token: str = Field(min_length=20, max_length=256)


class ResetInput(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=12, max_length=128)


class CodeInput(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class Login2FAInput(BaseModel):
    challenge_token: str = Field(min_length=32, max_length=128)
    code: str = Field(pattern=r"^\d{6}$")


@router.post("/auth/resend-verification")
def resend_verification(user: User = CURRENT, db: Session = DB):
    if user.verification_status == "verified":
        return {"sent": True}
    send_action(db, user, "verify")
    db.commit()
    return {"sent": True}


@router.post("/auth/verify-email")
def verify_email(payload: TokenInput, db: Session = DB):
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    action = db.scalar(select(EmailAction).where(EmailAction.token_hash == digest, EmailAction.action == "verify"))
    if action is None or action.used_at is not None or _is_expired(action.expires_at):
        raise HTTPException(status_code=400, detail="Lien invalide ou expiré.")
    user = db.get(User, action.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    user.email_verified_at = datetime.now(UTC)
    action.used_at = datetime.now(UTC)
    db.commit()
    return {"email_verified": True}


@router.post("/auth/password-reset/request")
def request_password_reset(payload: EmailInput, request: Request, db: Session = DB):
    from agora_api.workspace import client_ip

    email = payload.email.strip().lower()
    peer_ip = client_ip(request) or "unknown"
    fingerprint = hashlib.sha256(f"password-reset\\0{email}\\0{peer_ip}".encode()).hexdigest()
    now = datetime.now(UTC)
    window_start = now - timedelta(hours=1)
    attempts = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.fingerprint == fingerprint,
            LoginAttempt.attempted_at >= window_start,
        )
    ) or 0
    if attempts >= 3:
        oldest = db.scalar(
            select(LoginAttempt.attempted_at)
            .where(LoginAttempt.fingerprint == fingerprint, LoginAttempt.attempted_at >= window_start)
            .order_by(LoginAttempt.attempted_at.asc())
            .limit(1)
        )
        if oldest is not None and oldest.tzinfo is None:
            oldest = oldest.replace(tzinfo=UTC)
        retry_after = max(1, int((oldest + timedelta(hours=1) - now).total_seconds())) if oldest else 60
        raise HTTPException(
            status_code=429,
            detail="Trop de demandes de réinitialisation. Réessaie plus tard.",
            headers={"Retry-After": str(retry_after)},
        )
    if attempts == 0:
        db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < now - timedelta(days=1)))
    db.add(LoginAttempt(fingerprint=fingerprint, attempted_at=now))
    db.commit()

    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        send_action(db, user, "reset")
        db.commit()
    return {"sent": True, "message": "Si cette adresse existe, un e-mail sera envoyé."}


@router.post("/auth/password-reset/confirm")
def confirm_password_reset(payload: ResetInput, db: Session = DB):
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    action = db.scalar(select(EmailAction).where(EmailAction.token_hash == digest, EmailAction.action == "reset"))
    if action is None or action.used_at is not None or _is_expired(action.expires_at):
        raise HTTPException(status_code=400, detail="Lien invalide ou expiré.")
    user = db.get(User, action.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    user.password_hash = _password_hash(payload.password)
    action.used_at = datetime.now(UTC)
    sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))).all()
    for session in sessions:
        session.revoked_at = datetime.now(UTC)
    db.commit()
    return {"password_changed": True}


@router.get("/auth/2fa/status")
def two_factor_status(user: User = CURRENT, db: Session = DB):
    item = db.get(TwoFactorSecret, user.id)
    return {"enabled": bool(item and item.enabled)}


@router.post("/auth/2fa/setup")
def setup_2fa(user: User = CURRENT, db: Session = DB):
    existing = db.get(TwoFactorSecret, user.id)
    if existing and existing.enabled:
        raise HTTPException(status_code=409, detail="La double authentification est déjà activée.")
    secret = secrets.token_bytes(20)
    encoded = base64.b32encode(secret).decode().rstrip("=")
    encrypted = _fernet().encrypt(encoded.encode()).decode()
    if existing:
        existing.secret_encrypted = encrypted
    else:
        db.add(TwoFactorSecret(user_id=user.id, secret_encrypted=encrypted, enabled=False))
    db.commit()
    uri = f"otpauth://totp/AGORA:{quote(user.email)}?secret={encoded}&issuer=AGORA&algorithm=SHA1&digits=6&period=30"
    return {"secret": encoded, "otpauth_uri": uri, "message": "Ajoute ce compte dans une application d'authentification puis confirme le code."}


@router.post("/auth/2fa/enable")
def enable_2fa(payload: CodeInput, user: User = CURRENT, db: Session = DB):
    item = db.get(TwoFactorSecret, user.id)
    if item is None:
        raise HTTPException(status_code=404, detail="Commence par configurer la double authentification.")
    fingerprint, now = _check_totp_attempt_limit(db, user.id, "enable")
    try:
        encoded = _fernet().decrypt(item.secret_encrypted.encode()).decode()
        secret = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Secret 2FA illisible.") from None
    if not _verify_totp(secret, payload.code):
        _record_bad_totp_attempt(db, fingerprint, now)
        raise HTTPException(status_code=400, detail="Code incorrect.")
    db.execute(delete(LoginAttempt).where(LoginAttempt.fingerprint == fingerprint))
    item.enabled = True
    db.commit()
    return {"enabled": True}


@router.post("/auth/2fa/disable")
def disable_2fa(payload: dict, user: User = CURRENT, db: Session = DB):
    item = db.get(TwoFactorSecret, user.id)
    if item is None or not item.enabled or not _verify_password(str(payload.get("password", "")), user.password_hash):
        raise HTTPException(status_code=400, detail="Mot de passe incorrect ou 2FA inactive.")
    fingerprint, now = _check_totp_attempt_limit(db, user.id, "disable")
    try:
        encoded = _fernet().decrypt(item.secret_encrypted.encode()).decode()
        secret = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Secret 2FA illisible.") from None
    if not _verify_totp(secret, str(payload.get("code", ""))):
        _record_bad_totp_attempt(db, fingerprint, now)
        raise HTTPException(status_code=400, detail="Code 2FA incorrect.")
    db.execute(delete(LoginAttempt).where(LoginAttempt.fingerprint == fingerprint))
    db.delete(item)
    db.commit()
    return {"enabled": False}


@router.post("/auth/2fa/login")
def complete_2fa_login(payload: Login2FAInput, db: Session = DB):
    challenge_hash = hashlib.sha256(payload.challenge_token.encode()).hexdigest()
    challenge = db.scalar(select(LoginChallenge).where(LoginChallenge.token_hash == challenge_hash))
    now = datetime.now(UTC)
    if challenge is None or challenge.used_at is not None or _is_expired(challenge.expires_at):
        raise HTTPException(status_code=401, detail="Code de connexion expiré ou déjà utilisé.")
    user = db.get(User, challenge.user_id)
    item = db.get(TwoFactorSecret, challenge.user_id)
    if user is None or item is None or not item.enabled:
        raise HTTPException(status_code=401, detail="Connexion invalide.")
    try:
        encoded = _fernet().decrypt(item.secret_encrypted.encode()).decode()
        secret = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Secret 2FA illisible.") from None
    attempt_fingerprint = hashlib.sha256(f"2fa\\0{challenge_hash}".encode()).hexdigest()
    window_start = now - timedelta(minutes=5)
    attempts = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.fingerprint == attempt_fingerprint,
            LoginAttempt.attempted_at >= window_start,
        )
    ) or 0
    if attempts >= 5:
        expiry = challenge.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        retry_after = max(1, int((expiry - now).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail="Trop de codes incorrects. Cette tentative de connexion est bloquée.",
            headers={"Retry-After": str(retry_after)},
        )
    if not _verify_totp(secret, payload.code):
        if attempts == 0:
            db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < now - timedelta(days=1)))
        db.add(LoginAttempt(fingerprint=attempt_fingerprint, attempted_at=now))
        db.commit()
        raise HTTPException(status_code=401, detail="Code incorrect.")
    db.execute(delete(LoginAttempt).where(LoginAttempt.fingerprint == attempt_fingerprint))
    # Consume atomically so concurrent requests cannot redeem the same challenge twice.
    consumed = db.execute(
        update(LoginChallenge)
        .where(
            LoginChallenge.id == challenge.id,
            LoginChallenge.used_at.is_(None),
            LoginChallenge.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=401, detail="Code de connexion expiré ou déjà utilisé.")
    token = secrets.token_urlsafe(48)
    db.add(UserSession(id=uuid4(), user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
                       expires_at=now + timedelta(days=14)))
    db.commit()
    return {"access_token": token, "token_type": "bearer", "expires_in": str(14 * 24 * 3600)}
