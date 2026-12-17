from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agora_api.database import get_db
from agora_api.models import PlatformRole, User
from agora_api.settings import settings

router = APIRouter(prefix="/setup", tags=["initial-setup"])
DB = Depends(get_db)


class FounderSetup(BaseModel):
    first_founder_email: str = Field(min_length=5, max_length=320)
    second_founder_email: str = Field(min_length=5, max_length=320)


@router.post("/founders", status_code=201)
def initialize_founders(payload: FounderSetup, x_setup_secret: str | None = Header(default=None), db: Session = DB):
    configured_secret = settings.setup_secret
    if len(configured_secret) < 32:
        raise HTTPException(status_code=503, detail="Initialisation désactivée : AGORA_SETUP_SECRET doit contenir au moins 32 caractères.")
    if not x_setup_secret or not secrets.compare_digest(x_setup_secret, configured_secret):
        raise HTTPException(status_code=403, detail="Clé d'initialisation invalide.")
    count = db.scalar(select(func.count()).select_from(PlatformRole).where(PlatformRole.role == "founder")) or 0
    if count:
        raise HTTPException(status_code=409, detail="Les comptes fondateurs sont déjà initialisés.")
    emails = {payload.first_founder_email.strip().lower(), payload.second_founder_email.strip().lower()}
    if len(emails) != 2:
        raise HTTPException(status_code=422, detail="Deux adresses différentes sont nécessaires.")
    founders = db.scalars(select(User).where(User.email.in_(emails))).all()
    if len(founders) != 2:
        raise HTTPException(status_code=404, detail="Crée d'abord les deux comptes, puis relance l'initialisation.")
    if any(founder.account_type != "student" or founder.email_verified_at is None for founder in founders):
        raise HTTPException(
            status_code=409,
            detail="Les deux comptes fondateurs doivent être des comptes élèves avec une adresse e-mail vérifiée.",
        )
    # This one-time server-secret operation is an offline founder-identity checkpoint.
    # It must never bypass the student-only and email-verification requirements.
    for founder in founders:
        founder.verification_status = "verified"
        db.add(PlatformRole(user_id=founder.id, role="founder"))
    db.commit()
    return {"founders_created": 2, "message": "Les deux comptes fondateurs sont initialisés."}


class FirstFounderSetup(BaseModel):
    email: str = Field(min_length=5, max_length=320)


@router.post("/first-founder", status_code=201)
def initialize_first_founder(
    payload: FirstFounderSetup,
    x_setup_secret: str | None = Header(default=None),
    db: Session = DB,
):
    """One-time bootstrap for the first founder; leaves the second founder untouched."""
    configured_secret = settings.setup_secret
    if len(configured_secret) < 32:
        raise HTTPException(status_code=503, detail="Initialisation désactivée : AGORA_SETUP_SECRET doit contenir au moins 32 caractères.")
    if not x_setup_secret or not secrets.compare_digest(x_setup_secret, configured_secret):
        raise HTTPException(status_code=403, detail="Clé d'initialisation invalide.")
    count = db.scalar(select(func.count()).select_from(PlatformRole).where(PlatformRole.role == "founder")) or 0
    if count:
        raise HTTPException(status_code=409, detail="Un compte fondateur est déjà initialisé.")
    email = payload.email.strip().lower()
    founder = db.scalar(select(User).where(func.lower(User.email) == email))
    if founder is None:
        raise HTTPException(status_code=404, detail="Compte introuvable. Crée d'abord le compte indiqué.")
    if (
        founder.account_type != "student"
        or founder.email_verified_at is None
        or founder.verification_status != "verified"
    ):
        raise HTTPException(
            status_code=409,
            detail="Le compte fondateur doit être un compte élève avec une adresse e-mail et un statut vérifiés.",
        )
    db.add(PlatformRole(user_id=founder.id, role="founder"))
    db.commit()
    return {"founders_created": 1, "message": "Le premier compte fondateur est initialisé.", "email": founder.email}


@router.get("/founders/status")
def founder_status(db: Session = DB):
    count = db.scalar(select(func.count()).select_from(PlatformRole).where(PlatformRole.role == "founder")) or 0
    return {"initialized": bool(count), "founder_count": int(count)}
