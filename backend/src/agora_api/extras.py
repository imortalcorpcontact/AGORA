from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agora_api.auth import current_user, platform_roles, require_staff, require_verified
from agora_api.database import get_db
from agora_api.models import (
    Server,
    ServerJoinRequest,
    ServerMember,
    Suggestion,
    SuggestionVote,
    SupportMessage,
    User,
)

router = APIRouter(tags=["support", "suggestions", "server-access"])
DB = Depends(get_db)
CURRENT_USER_DEPENDENCY = Depends(current_user)
VERIFIED_USER_DEPENDENCY = Depends(require_verified)


class SupportInput(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    conversation_user_id: str | None = None


class SuggestionInput(BaseModel):
    title: str = Field(min_length=4, max_length=120)
    category: str = Field(pattern=r"^(subject|feature|improvement|design|bug|other)$")
    description: str = Field(min_length=10, max_length=4000)


class SuggestionDecision(BaseModel):
    status: str = Field(pattern=r"^(received|reviewing|accepted|in_development|completed|rejected)$")
    staff_response: str = Field(default="", max_length=2000)



@router.get("/support/conversations")
def support_conversations(user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = platform_roles(user.id, db)
    if not roles.intersection({"moderator", "admin", "founder"}):
        raise HTTPException(status_code=403, detail="Accès réservé à l'équipe AGORA.")
    rows = db.execute(
        select(
            SupportMessage.conversation_user_id,
            func.max(SupportMessage.created_at).label("last_message_at"),
            func.count(SupportMessage.id).label("message_count"),
        ).group_by(SupportMessage.conversation_user_id)
        .order_by(func.max(SupportMessage.created_at).desc())
        .limit(200)
    ).all()
    return [{
        "user_id": str(row.conversation_user_id),
        "last_message_at": row.last_message_at.isoformat(),
        "message_count": row.message_count,
    } for row in rows]


@router.get("/support/messages")
def support_history(conversation_user_id: str | None = None, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = platform_roles(user.id, db)
    is_staff = bool(roles.intersection({"moderator", "admin", "founder"}))
    target_id = conversation_user_id or str(user.id)
    if target_id != str(user.id) and not is_staff:
        raise HTTPException(status_code=403, detail="Conversation privée.")
    if is_staff and conversation_user_id is None:
        target_id = str(user.id)
    rows = db.scalars(select(SupportMessage).where(
        SupportMessage.conversation_user_id == target_id
    ).order_by(SupportMessage.created_at.asc()).limit(300)).all()
    return [{"id": str(row.id), "sender_user_id": str(row.sender_user_id),
             "body": row.body, "created_at": row.created_at.isoformat()} for row in rows]


@router.post("/support/messages", status_code=201)
def send_support_message(payload: SupportInput, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = platform_roles(user.id, db)
    is_staff = bool(roles.intersection({"moderator", "admin", "founder"}))
    conversation_id = payload.conversation_user_id or str(user.id)
    if conversation_id != str(user.id) and not is_staff:
        raise HTTPException(status_code=403, detail="Tu ne peux répondre qu'à ta propre conversation.")
    if conversation_id != str(user.id) and not db.get(User, conversation_id):
        raise HTTPException(status_code=404, detail="Compte introuvable.")
    message = SupportMessage(
        id=uuid4(), conversation_user_id=UUID(conversation_id),
        sender_user_id=user.id, body=payload.body.strip(),
    )
    db.add(message)
    db.commit()
    return {"id": str(message.id), "created_at": message.created_at.isoformat()}


@router.get("/suggestions")
def list_suggestions(user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    rows = db.scalars(select(Suggestion).order_by(Suggestion.created_at.desc()).limit(200)).all()
    return [{
        "id": str(item.id), "title": item.title, "category": item.category,
        "description": item.description, "status": item.status,
        "staff_response": item.staff_response,
        "votes": db.scalar(select(func.count()).select_from(SuggestionVote).where(SuggestionVote.suggestion_id == item.id)) or 0,
    } for item in rows]


@router.post("/suggestions", status_code=201)
def create_suggestion(payload: SuggestionInput, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    item = Suggestion(
        id=uuid4(), author_user_id=user.id, title=payload.title.strip(),
        category=payload.category, description=payload.description.strip(),
    )
    db.add(item)
    db.commit()
    return {"id": str(item.id), "status": item.status}


@router.post("/suggestions/{suggestion_id}/vote")
def toggle_suggestion_vote(suggestion_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    item = db.get(Suggestion, suggestion_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Suggestion introuvable.")
    vote = db.get(SuggestionVote, (suggestion_id, user.id))
    if vote:
        db.delete(vote)
        voted = False
    else:
        db.add(SuggestionVote(suggestion_id=suggestion_id, user_id=user.id))
        voted = True
    db.commit()
    count = db.scalar(select(func.count()).select_from(SuggestionVote).where(SuggestionVote.suggestion_id == suggestion_id)) or 0
    return {"voted": voted, "votes": count}


@router.patch("/suggestions/{suggestion_id}")
def update_suggestion(suggestion_id: UUID, payload: SuggestionDecision, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    require_staff(user, db)
    item = db.get(Suggestion, suggestion_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Suggestion introuvable.")
    item.status = payload.status
    item.staff_response = payload.staff_response.strip()
    item.updated_at = datetime.now(UTC)
    db.commit()
    return {"id": str(item.id), "status": item.status}


@router.delete("/admin/suggestions/{suggestion_id}")
def delete_suggestion(suggestion_id: UUID, user: User = CURRENT_USER_DEPENDENCY, db: Session = DB):
    roles = require_staff(user, db)
    if not roles.intersection({"admin", "founder"}):
        raise HTTPException(status_code=403, detail="Action réservée aux administrateurs.")
    item = db.get(Suggestion, suggestion_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Suggestion introuvable.")
    db.delete(item)
    db.commit()
    return {"suggestion_id": str(suggestion_id), "deleted": True}


@router.post("/servers/{server_id}/join-requests/{request_id}")
def decide_join_request(server_id: UUID, request_id: UUID, decision: str, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=404, detail="Serveur introuvable.")
    if server.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut traiter les demandes.")
    request = db.get(ServerJoinRequest, request_id)
    if request is None or request.server_id != server_id or request.status != "pending":
        raise HTTPException(status_code=404, detail="Demande introuvable.")
    if decision not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Décision invalide.")
    request.status = "approved" if decision == "approve" else "rejected"
    if decision == "approve":
        db.add(ServerMember(server_id=server_id, user_id=request.user_id, role="member"))
    db.commit()
    return {"request_id": str(request.id), "status": request.status}


@router.get("/servers/{server_id}/join-requests")
def list_join_requests(server_id: UUID, user: User = VERIFIED_USER_DEPENDENCY, db: Session = DB):
    server = db.get(Server, server_id)
    if server is None or server.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Accès réservé au propriétaire du serveur.")
    rows = db.scalars(select(ServerJoinRequest).where(
        ServerJoinRequest.server_id == server_id, ServerJoinRequest.status == "pending"
    ).order_by(ServerJoinRequest.created_at.asc())).all()
    return [{"id": str(row.id), "user_id": str(row.user_id), "created_at": row.created_at.isoformat()} for row in rows]
