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
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from agora_api.auth import _password_hash, _verify_password, current_user
from agora_api.database import get_db
from agora_api.models import EmailAction, LoginChallenge, TwoFactorSecret, User, UserSession
from agora_api.settings import settings
from agora_api.rate_limit import client_ip, enforce_rate_limit

router = APIRouter(tags=["account-security"])
DB = Depends(get_db)
CURRENT = Depends(current_user)


def _fernet() -> Fernet:
    key = settings.two_factor_encryption_key
    if not key:
        raise HTTPException(status_code=503, detail="AGORA_TWO_FACTOR_ENCRYPTION_KEY doit être configurée.")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError):
        raise HTTPException(status_code=503, detail="Clé de chiffrement 2FA invalide.") from None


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
def resend_verification(request: Request, user: User = CURRENT, db: Session = DB):
    enforce_rate_limit(db, "resend-verification-user", str(user.id), limit=3, window_seconds=3600)
    enforce_rate_limit(db, "resend-verification-ip", client_ip(request), limit=10, window_seconds=3600)
    if user.verification_status == "verified":
        return {"sent": True}
    send_action(db, user, "verify")
    db.commit()
    return {"sent": True}


@router.post("/auth/verify-email")
def verify_email(payload: TokenInput, request: Request, db: Session = DB):
    enforce_rate_limit(db, "verify-email-ip", client_ip(request), limit=10, window_seconds=900)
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
    email = payload.email.strip().lower()
    enforce_rate_limit(db, "password-reset-ip", client_ip(request), limit=10, window_seconds=3600)
    enforce_rate_limit(db, "password-reset-email", email, limit=3, window_seconds=3600)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        send_action(db, user, "reset")
        db.commit()
    return {"sent": True, "message": "Si cette adresse existe, un e-mail sera envoyé."}


@router.post("/auth/password-reset/confirm")
def confirm_password_reset(payload: ResetInput, request: Request, db: Session = DB):
    enforce_rate_limit(db, "password-reset-confirm-ip", client_ip(request), limit=10, window_seconds=900)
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
def setup_2fa(request: Request, user: User = CURRENT, db: Session = DB):
    enforce_rate_limit(db, "2fa-setup-user", str(user.id), limit=5, window_seconds=900)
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
def enable_2fa(payload: CodeInput, request: Request, user: User = CURRENT, db: Session = DB):
    enforce_rate_limit(db, "2fa-enable-user", str(user.id), limit=5, window_seconds=900)
    item = db.get(TwoFactorSecret, user.id)
    if item is None:
        raise HTTPException(status_code=404, detail="Commence par configurer la double authentification.")
    try:
        encoded = _fernet().decrypt(item.secret_encrypted.encode()).decode()
        secret = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Secret 2FA illisible.") from None
    if not _verify_totp(secret, payload.code):
        raise HTTPException(status_code=400, detail="Code incorrect.")
    item.enabled = True
    db.commit()
    return {"enabled": True}


@router.post("/auth/2fa/disable")
def disable_2fa(payload: dict, request: Request, user: User = CURRENT, db: Session = DB):
    enforce_rate_limit(db, "2fa-disable-user", str(user.id), limit=5, window_seconds=900)
    item = db.get(TwoFactorSecret, user.id)
    if item is None or not item.enabled or not _verify_password(str(payload.get("password", "")), user.password_hash):
        raise HTTPException(status_code=400, detail="Mot de passe incorrect ou 2FA inactive.")
    try:
        encoded = _fernet().decrypt(item.secret_encrypted.encode()).decode()
        secret = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Secret 2FA illisible.") from None
    if not _verify_totp(secret, str(payload.get("code", ""))):
        raise HTTPException(status_code=400, detail="Code 2FA incorrect.")
    db.delete(item)
    db.commit()
    return {"enabled": False}


@router.post("/auth/2fa/login")
def complete_2fa_login(payload: Login2FAInput, request: Request, db: Session = DB):
    enforce_rate_limit(db, "2fa-login-ip", client_ip(request), limit=20, window_seconds=900)
    challenge_hash = hashlib.sha256(payload.challenge_token.encode()).hexdigest()
    enforce_rate_limit(db, "2fa-login-challenge", challenge_hash, limit=5, window_seconds=900)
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
    if not _verify_totp(secret, payload.code):
        raise HTTPException(status_code=401, detail="Code incorrect.")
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
