from __future__ import annotations

import asyncio
import secrets
import time
from collections import defaultdict
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import and_, or_, select

from agora_api.auth import require_verified
from agora_api.database import get_db, get_session_factory
from agora_api.models import AppNotification, ServerMember, User, VoiceRoom
from agora_api.social import can

router = APIRouter(tags=["realtime"])
DB = Depends(get_db)
VERIFIED_USER = Depends(require_verified)
_tickets: dict[str, tuple[UUID, float]] = {}
_voice_peers: dict[str, dict[WebSocket, str]] = defaultdict(dict)


@router.post("/realtime/ticket")
def create_realtime_ticket(user: User = VERIFIED_USER):
    now = time.time()
    for key, (_, expiry) in list(_tickets.items()):
        if expiry < now:
            _tickets.pop(key, None)
    ticket = secrets.token_urlsafe(32)
    _tickets[ticket] = (user.id, now + 60)
    return {"ticket": ticket, "expires_in": 60}


def _consume_ticket(ticket: str) -> UUID | None:
    item = _tickets.pop(ticket, None)
    if item is None or item[1] < time.time():
        return None
    return item[0]


@router.websocket("/realtime/notifications")
async def notification_socket(websocket: WebSocket, ticket: str):
    user_id = _consume_ticket(ticket)
    if user_id is None:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    last_seen: tuple[datetime, UUID] | None = None
    try:
        while True:
            with get_session_factory()() as db:
                query = select(AppNotification).where(AppNotification.recipient_id == user_id)
                if last_seen is not None:
                    last_timestamp, last_id = last_seen
                    query = query.where(or_(
                        AppNotification.created_at > last_timestamp,
                        and_(
                            AppNotification.created_at == last_timestamp,
                            AppNotification.id > last_id,
                        ),
                    ))
                rows = db.scalars(
                    query.order_by(AppNotification.created_at.asc(), AppNotification.id.asc()).limit(50)
                ).all()
                events = [{"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body,
                           "created_at": n.created_at.isoformat()} for n in rows]
                if rows:
                    last_seen = (rows[-1].created_at, rows[-1].id)
            if events:
                await websocket.send_json({"type": "notifications", "items": events})
            await asyncio.sleep(2)
    except (WebSocketDisconnect, RuntimeError):
        return


@router.websocket("/realtime/voice/{room_id}")
async def voice_signaling_socket(websocket: WebSocket, room_id: str, ticket: str):
    user_id = _consume_ticket(ticket)
    if user_id is None:
        await websocket.close(code=4401)
        return
    try:
        room_uuid = UUID(room_id)
    except ValueError:
        await websocket.close(code=4400)
        return
    with get_session_factory()() as db:
        room = db.get(VoiceRoom, room_uuid)
        membership = db.get(ServerMember, (room.server_id, user_id)) if room else None
        if room is None or membership is None or not can(room.server_id, user_id, "join_voice", db, room_uuid, "voice"):
            await websocket.close(code=4403)
            return
    await websocket.accept()
    key = str(room_uuid)
    peers = _voice_peers[key]
    await websocket.send_json({"type": "joined", "peer_count": len(peers)})
    peers[websocket] = str(user_id)
    try:
        for peer, peer_id in list(peers.items()):
            if peer is not websocket:
                await peer.send_json({"type": "peer_joined", "peer_id": str(user_id)})
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict) or data.get("type") not in {"offer", "answer", "ice", "leave"}:
                continue
            if len(str(data)) > 16000:
                continue
            payload = {"type": data["type"], "peer_id": str(user_id), "data": data.get("data")}
            target_id = data.get("data", {}).get("to") if isinstance(data.get("data"), dict) else None
            for peer, peer_id in list(peers.items()):
                if peer is websocket or (target_id and peer_id != target_id):
                    continue
                try:
                    await peer.send_json(payload)
                except RuntimeError:
                    peers.pop(peer, None)
            if data["type"] == "leave":
                break
    except WebSocketDisconnect:
        pass
    finally:
        peers.pop(websocket, None)
        for peer in list(peers):
            try:
                await peer.send_json({"type": "peer_left", "peer_id": str(user_id)})
            except RuntimeError:
                peers.pop(peer, None)
        if not peers:
            _voice_peers.pop(key, None)
