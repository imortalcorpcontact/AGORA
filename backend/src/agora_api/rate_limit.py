from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address

from fastapi import HTTPException, Request
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from agora_api.models import SecurityRateLimit


def client_ip(request: Request) -> str:
    """Use forwarded client IP only when the direct peer is a local reverse proxy."""
    peer = request.client.host if request.client else "unknown"
    try:
        if ip_address(peer).is_loopback:
            forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
            if forwarded:
                return str(ip_address(forwarded))
    except ValueError:
        pass
    return peer[:64]


def enforce_rate_limit(
    db: Session,
    scope: str,
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    """Atomically count requests in a persistent, shared database time window."""
    raw_key = f"{scope}:{identifier}".encode("utf-8", errors="replace")
    key = hashlib.sha256(raw_key).hexdigest()
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=window_seconds)
    dialect = db.get_bind().dialect.name
    insert = pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
    if insert is None:
        raise HTTPException(status_code=503, detail="Protection anti-abus indisponible pour cette base de données.")

    statement = insert(SecurityRateLimit).values(
        key=key,
        window_started_at=now,
        hits=1,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[SecurityRateLimit.key],
        set_={
            "hits": case(
                (SecurityRateLimit.window_started_at <= cutoff, 1),
                else_=SecurityRateLimit.hits + 1,
            ),
            "window_started_at": case(
                (SecurityRateLimit.window_started_at <= cutoff, now),
                else_=SecurityRateLimit.window_started_at,
            ),
        },
    ).returning(SecurityRateLimit.hits)
    hits = db.execute(statement).scalar_one()
    if hits == 1:
        db.execute(
            delete(SecurityRateLimit).where(
                SecurityRateLimit.window_started_at < now - timedelta(days=1)
            )
        )
    db.commit()
    if hits > limit:
        row = db.get(SecurityRateLimit, key)
        started = row.window_started_at if row else now
        if started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        retry_after = max(1, int(window_seconds - (now - started).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail="Trop de tentatives. Réessaie plus tard.",
            headers={"Retry-After": str(retry_after)},
        )
