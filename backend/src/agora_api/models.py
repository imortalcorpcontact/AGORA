from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import CHAR, TypeDecorator


class UUIDType(TypeDecorator[UUID]):
    impl = CHAR(36)
    cache_ok = True

    def process_bind_param(self, value: UUID | str | None, dialect: object) -> str | None:
        if value is None:
            return None
        return str(value)

    def process_result_value(self, value: str | None, dialect: object) -> UUID | None:
        return UUID(value) if value is not None else None


class Base(DeclarativeBase):
    pass


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("account_type IN ('student', 'teacher', 'admin')", name="ck_users_account_type"),
        CheckConstraint("verification_status IN ('pending', 'verified', 'rejected')", name="ck_users_verification_status"),
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("handle", name="uq_users_handle"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(40), nullable=False)
    handle: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    account_type: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    school_establishment: Mapped[str] = mapped_column(String(120), nullable=False, default="", index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserCharterAcceptance(Base):
    __tablename__ = "user_charter_acceptances"
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class UserSession(Base):
    __tablename__ = "user_sessions"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=True)
    user: Mapped[User] = relationship(back_populates="sessions")


class SchoolCardEvidence(Base):
    __tablename__ = "school_card_evidence"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_school_card_evidence_user"),
        CheckConstraint(
            "byte_size > 0 AND byte_size <= 20971520",
            name="ck_school_card_evidence_size",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(32), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PlatformRole(Base):
    __tablename__ = "platform_roles"
    __table_args__ = (
        CheckConstraint("role IN ('moderator', 'admin', 'founder', 'teacher', 'cpe', 'school_admin', 'school_staff', 'parent')", name="ck_platform_roles_role"),
        UniqueConstraint("user_id", "role", name="uq_platform_roles_user_role"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("status IN ('received', 'reviewing', 'action_taken', 'dismissed')", name="ck_reports_status"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    reporter_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    target_user_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    message_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="received", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ReportEvidence(Base):
    __tablename__ = "report_evidence"
    __table_args__ = (
        CheckConstraint("byte_size > 0 AND byte_size <= 5242880", name="ck_report_evidence_size"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    report_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(32), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ModerationAction(Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (
        CheckConstraint("duration_hours IS NULL OR duration_hours BETWEEN 1 AND 8760", name="ck_moderation_action_duration"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    report_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("reports.id", ondelete="RESTRICT"), nullable=False)
    moderator_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    target_user_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    duration_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ModerationAuditLog(Base):
    __tablename__ = "moderation_audit_log"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    report_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("reports.id", ondelete="RESTRICT"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str] = mapped_column(String(2000), default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ModerationNotification(Base):
    __tablename__ = "moderation_notifications"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    recipient_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    report_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("reports.id", ondelete="CASCADE"), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Server(Base):
    __tablename__ = "servers"
    __table_args__ = (CheckConstraint("visibility IN ('public', 'private', 'request')", name="ck_servers_visibility"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    visibility: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    school_establishment: Mapped[str] = mapped_column(String(120), nullable=False, default="", index=True)
    category: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    subcategory: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    tags: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    join_questions_json: Mapped[str] = mapped_column(String(4000), default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerMember(Base):
    __tablename__ = "server_members"
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default="member", nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerChannel(Base):
    __tablename__ = "server_channels"
    __table_args__ = (
        CheckConstraint("channel_type IN ('text','voice')", name="ck_server_channels_type"),
        UniqueConstraint("server_id", "name", "channel_type", name="uq_server_channel_name_type"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    channel_type: Mapped[str] = mapped_column(String(8), nullable=False)
    created_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("server_channels.id", ondelete="SET NULL"), nullable=True, index=True)
    author_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    content: Mapped[str] = mapped_column(String(10000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UserSanction(Base):
    __tablename__ = "user_sanctions"
    __table_args__ = (
        CheckConstraint("sanction_type IN ('warning', 'remove_message', 'temporary_restriction', 'temporary_ban', 'permanent_ban')", name="ck_user_sanctions_type"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    target_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    moderator_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    sanction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

class SupportMessage(Base):
    __tablename__ = "support_messages"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    conversation_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    body: Mapped[str] = mapped_column(String(4000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Suggestion(Base):
    __tablename__ = "suggestions"
    __table_args__ = (
        CheckConstraint("status IN ('received', 'reviewing', 'accepted', 'in_development', 'completed', 'rejected')", name="ck_suggestions_status"),
        CheckConstraint("category IN ('subject', 'feature', 'improvement', 'design', 'bug', 'other')", name="ck_suggestions_category"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    author_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(4000), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="received", nullable=False)
    staff_response: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SuggestionVote(Base):
    __tablename__ = "suggestion_votes"
    suggestion_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("suggestions.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerJoinRequest(Base):
    __tablename__ = "server_join_requests"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_server_join_requests_status"),
        UniqueConstraint("server_id", "user_id", name="uq_server_join_requests_server_user"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending", nullable=False)
    answers_json: Mapped[str] = mapped_column(String(8000), default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    bio: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    avatar_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    banner_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="online", nullable=False)
    theme: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    pronouns: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class FriendRequest(Base):
    __tablename__ = "friend_requests"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'accepted', 'rejected', 'blocked')", name="ck_friend_requests_status"),
        UniqueConstraint("sender_id", "recipient_id", name="uq_friend_requests_pair"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    sender_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recipient_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class DirectConversation(Base):
    __tablename__ = "direct_conversations"
    __table_args__ = (UniqueConstraint("user_low_id", "user_high_id", name="uq_direct_conversation_pair"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_low_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_high_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class DirectMessage(Base):
    __tablename__ = "direct_messages"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("direct_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    content: Mapped[str] = mapped_column(String(10000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Attachment(Base):
    __tablename__ = "attachments"
    __table_args__ = (CheckConstraint("byte_size > 0 AND byte_size <= 104857600", name="ck_attachments_size"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    uploader_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    server_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=True)
    message_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=True)
    direct_message_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("direct_messages.id", ondelete="CASCADE"), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerPermission(Base):
    __tablename__ = "server_permissions"
    __table_args__ = (UniqueConstraint("server_id", "role", "permission", name="uq_server_permission"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    permission: Mapped[str] = mapped_column(String(64), nullable=False)
    allowed: Mapped[bool] = mapped_column(default=False, nullable=False)


class ServerInvite(Base):
    __tablename__ = "server_invites"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AppNotification(Base):
    __tablename__ = "app_notifications"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    recipient_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    payload: Mapped[str] = mapped_column(String(2000), default="{}", nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class VoiceRoom(Base):
    __tablename__ = "voice_rooms"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    created_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class EmailAction(Base):
    __tablename__ = "email_actions"
    __table_args__ = (CheckConstraint("action IN ('verify', 'reset')", name="ck_email_actions_action"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(12), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TwoFactorSecret(Base):
    __tablename__ = "two_factor_secrets"
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    secret_encrypted: Mapped[str] = mapped_column(String(128), nullable=False)
    enabled: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

class LoginChallenge(Base):
    __tablename__ = "login_challenges"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerRole(Base):
    __tablename__ = "server_roles"
    __table_args__ = (UniqueConstraint("server_id", "name", name="uq_server_role_name"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    color: Mapped[str] = mapped_column(String(7), default="#99aab5", nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    permissions: Mapped[str] = mapped_column(String(4000), default="[]", nullable=False)
    mentionable: Mapped[bool] = mapped_column(default=False, nullable=False)
    hoist: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ServerMemberRole(Base):
    __tablename__ = "server_member_roles"
    __table_args__ = (UniqueConstraint("server_id", "user_id", "role_id", name="uq_server_member_role"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("server_roles.id", ondelete="CASCADE"), nullable=False, index=True)


class ServerChannelCategory(Base):
    __tablename__ = "server_channel_categories"
    __table_args__ = (UniqueConstraint("server_id", "name", name="uq_server_channel_category_name"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ServerChannelConfig(Base):
    __tablename__ = "server_channel_configs"
    __table_args__ = (UniqueConstraint("server_id", "channel_id", "channel_type", name="uq_server_channel_config"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False, index=True)
    channel_type: Mapped[str] = mapped_column(String(8), nullable=False)
    category_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("server_channel_categories.id", ondelete="SET NULL"), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    topic: Mapped[str] = mapped_column(String(1024), default="", nullable=False)


class ServerChannelPermission(Base):
    __tablename__ = "server_channel_permissions"
    __table_args__ = (UniqueConstraint("server_id", "channel_id", "channel_type", "target_type", "target_id", name="uq_server_channel_permission_target"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False, index=True)
    channel_type: Mapped[str] = mapped_column(String(8), nullable=False)
    target_type: Mapped[str] = mapped_column(String(8), nullable=False)
    target_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False)
    allow_permissions: Mapped[str] = mapped_column(String(4000), default="[]", nullable=False)
    deny_permissions: Mapped[str] = mapped_column(String(4000), default="[]", nullable=False)


class PlatformAuditEvent(Base):
    __tablename__ = "platform_audit_events"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    target_user_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    target_message_id: Mapped[UUID | None] = mapped_column(UUIDType(), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    details: Mapped[str] = mapped_column(String(3000), default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)



class DeletedAccountRecord(Base):
    __tablename__ = "deleted_account_records"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    former_username: Mapped[str] = mapped_column(String(40), nullable=False)
    former_handle: Mapped[str] = mapped_column(String(32), nullable=False)
    former_email: Mapped[str] = mapped_column(String(320), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    deleted_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MembershipSnapshot(Base):
    __tablename__ = "membership_snapshots"
    __table_args__ = (UniqueConstraint("sanction_id", "server_id", "user_id", name="uq_membership_snapshot"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    sanction_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False, index=True)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IPBan(Base):
    __tablename__ = "ip_bans"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ModerationAppeal(Base):
    __tablename__ = "moderation_appeals"
    __table_args__ = (UniqueConstraint("sanction_id", "user_id", name="uq_moderation_appeal_sanction_user"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    sanction_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    message: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    staff_response: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    reviewed_by: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MessageReaction(Base):
    __tablename__ = "message_reactions"
    __table_args__ = (UniqueConstraint("message_id", "user_id", "emoji", name="uq_message_reaction"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    emoji: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MessagePin(Base):
    __tablename__ = "message_pins"
    __table_args__ = (UniqueConstraint("message_id", name="uq_message_pin"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    pinned_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MessageReply(Base):
    __tablename__ = "message_replies"
    __table_args__ = (UniqueConstraint("message_id", name="uq_message_reply"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    reply_to_message_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)


class MessageDraft(Base):
    __tablename__ = "message_drafts"
    __table_args__ = (UniqueConstraint("user_id", "channel_id", name="uq_message_draft_user_channel"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("server_channels.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(String(10000), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    kind: Mapped[str] = mapped_column(String(24), default="event", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TimetableEntry(Base):
    __tablename__ = "timetable_entries"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_at: Mapped[str] = mapped_column(String(5), nullable=False)
    ends_at: Mapped[str] = mapped_column(String(5), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    room: Mapped[str] = mapped_column(String(40), default="", nullable=False)


class StudyQuiz(Base):
    __tablename__ = "study_quizzes"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    questions_json: Mapped[str] = mapped_column(String(20000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class WorkspacePoll(Base):
    __tablename__ = "workspace_polls"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    options_json: Mapped[str] = mapped_column(String(4000), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class WorkspacePollVote(Base):
    __tablename__ = "workspace_poll_votes"
    __table_args__ = (UniqueConstraint("poll_id", "user_id", name="uq_workspace_poll_vote"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    poll_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("workspace_polls.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    option_index: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudyTask(Base):
    __tablename__ = "study_tasks"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudyTaskCompletion(Base):
    __tablename__ = "study_task_completions"
    __table_args__ = (UniqueConstraint("task_id", "user_id", name="uq_study_task_completion"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("study_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ForumTopic(Base):
    __tablename__ = "forum_topics"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    author_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    content: Mapped[str] = mapped_column(String(12000), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="Général", nullable=False)
    tags_json: Mapped[str] = mapped_column(String(1200), default="[]", nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ForumReply(Base):
    __tablename__ = "forum_replies"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    topic_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("forum_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(String(8000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudyGroup(Base):
    __tablename__ = "study_groups"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[UUID | None] = mapped_column(UUIDType(), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class StudyGroupMember(Base):
    __tablename__ = "study_group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_study_group_member"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    group_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("study_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class CommunityEvent(Base):
    __tablename__ = "community_events"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class EventRSVP(Base):
    __tablename__ = "event_rsvps"
    __table_args__ = (UniqueConstraint("event_id", "user_id", name="uq_event_rsvp"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("community_events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserBadge(Base):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_key", name="uq_user_badge"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    badge_key: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    awarded_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PlatformSetting(Base):
    __tablename__ = "platform_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(1000), nullable=False)
    updated_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SpamEvent(Base):
    __tablename__ = "spam_events"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MessageTrash(Base):
    __tablename__ = "message_trash"
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    message_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False, index=True)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False, index=True)
    author_user_id: Mapped[UUID] = mapped_column(UUIDType(), nullable=False)
    content: Mapped[str] = mapped_column(String(10000), nullable=False)
    deleted_by: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    purge_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StudyGroupMembershipSnapshot(Base):
    __tablename__ = "study_group_membership_snapshots"
    __table_args__ = (UniqueConstraint("sanction_id", "group_id", "user_id", name="uq_study_group_membership_snapshot"),)
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    sanction_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("study_groups.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)



class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempts_fingerprint_attempted_at", "fingerprint", "attempted_at"),
        Index("ix_login_attempts_attempted_at", "attempted_at"),
    )

    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ServerEmoji(Base):
    __tablename__ = "server_emojis"
    __table_args__ = (
        UniqueConstraint("server_id", "name", name="uq_server_emoji_name"),
        CheckConstraint(
            "name ~ '^[a-z0-9_]{2,32}$'",
            name="ck_server_emoji_name",
        ).ddl_if(dialect="postgresql"),
        CheckConstraint(
            "length(name) BETWEEN 2 AND 32 AND name NOT GLOB '*[^a-z0-9_]*'",
            name="ck_server_emoji_name_sqlite",
        ).ddl_if(dialect="sqlite"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    attachment_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("attachments.id", ondelete="CASCADE"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    creator_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
",
            name="ck_server_emoji_name",
        ).ddl_if(dialect="postgresql"),
        CheckConstraint(
            "length(name) BETWEEN 2 AND 32 AND name NOT GLOB '*[^a-z0-9_]*'",
            name="ck_server_emoji_name_sqlite",
        ).ddl_if(dialect="sqlite"),
    )
    id: Mapped[UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid4)
    server_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("servers.id", ondelete="CASCADE"), nullable=False, index=True)
    attachment_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("attachments.id", ondelete="CASCADE"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    creator_user_id: Mapped[UUID] = mapped_column(UUIDType(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
