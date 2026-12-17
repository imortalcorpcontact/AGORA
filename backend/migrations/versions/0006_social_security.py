# ruff: noqa: I001
"""Add social, messaging, realtime, attachment and account security features."""
from alembic import op
import sqlalchemy as sa

revision = "0006_social_security"
down_revision = "0005_support_suggestions"
branch_labels = None
depends_on = None

def upgrade() -> None:
    uid = sa.CHAR(36)
    now = sa.DateTime(timezone=True)
    op.create_table("user_profiles",
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("bio", sa.String(500), nullable=False, server_default=""),
        sa.Column("avatar_key", sa.String(128)), sa.Column("banner_key", sa.String(128)),
        sa.Column("status", sa.String(20), nullable=False, server_default="online"),
        sa.Column("theme", sa.String(20), nullable=False, server_default="system"),
        sa.Column("pronouns", sa.String(40), nullable=False, server_default=""),
        sa.Column("updated_at", now, nullable=False))
    op.create_table("friend_requests",
        sa.Column("id", uid, primary_key=True),
        sa.Column("sender_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("created_at", now, nullable=False), sa.Column("updated_at", now, nullable=False),
        sa.CheckConstraint("status IN ('pending','accepted','rejected','blocked')", name="ck_friend_requests_status"),
        sa.UniqueConstraint("sender_id","recipient_id",name="uq_friend_requests_pair"))
    op.create_table("direct_conversations",
        sa.Column("id", uid, primary_key=True),
        sa.Column("user_low_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_high_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.UniqueConstraint("user_low_id","user_high_id",name="uq_direct_conversation_pair"))
    op.create_table("direct_messages",
        sa.Column("id", uid, primary_key=True),
        sa.Column("conversation_id", uid, sa.ForeignKey("direct_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("content", sa.String(10000), nullable=False), sa.Column("created_at", now, nullable=False))
    op.create_index("ix_direct_messages_conversation_id","direct_messages",["conversation_id"])
    op.create_table("attachments",
        sa.Column("id", uid, primary_key=True),
        sa.Column("uploader_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE")),
        sa.Column("message_id", uid, sa.ForeignKey("messages.id", ondelete="CASCADE")),
        sa.Column("direct_message_id", uid, sa.ForeignKey("direct_messages.id", ondelete="CASCADE")),
        sa.Column("filename", sa.String(255), nullable=False), sa.Column("storage_key", sa.String(128), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(120), nullable=False), sa.Column("byte_size", sa.Integer, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False), sa.Column("created_at", now, nullable=False),
        sa.CheckConstraint("byte_size > 0 AND byte_size <= 26214400", name="ck_attachments_size"))
    op.create_index("ix_attachments_uploader_id","attachments",["uploader_id"])
    op.create_table("server_permissions",
        sa.Column("id", uid, primary_key=True),
        sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(24), nullable=False), sa.Column("permission", sa.String(64), nullable=False),
        sa.Column("allowed", sa.Boolean, nullable=False),
        sa.UniqueConstraint("server_id","role","permission",name="uq_server_permission"))
    op.create_index("ix_server_permissions_server_id","server_permissions",["server_id"])
    op.create_table("server_invites",
        sa.Column("id", uid, primary_key=True),
        sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("creator_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("max_uses", sa.Integer), sa.Column("uses", sa.Integer, nullable=False, server_default="0"),
        sa.Column("expires_at", now), sa.Column("created_at", now, nullable=False))
    op.create_index("ix_server_invites_server_id","server_invites",["server_id"])
    op.create_table("app_notifications",
        sa.Column("id", uid, primary_key=True),
        sa.Column("recipient_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False), sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.String(500), nullable=False, server_default=""),
        sa.Column("payload", sa.String(2000), nullable=False, server_default="{}"),
        sa.Column("read_at", now), sa.Column("created_at", now, nullable=False))
    op.create_index("ix_app_notifications_recipient_id","app_notifications",["recipient_id"])
    op.create_table("voice_rooms",
        sa.Column("id", uid, primary_key=True),
        sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("created_by", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", now, nullable=False))
    op.create_index("ix_voice_rooms_server_id","voice_rooms",["server_id"])
    op.create_table("email_actions",
        sa.Column("id", uid, primary_key=True),
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(12), nullable=False), sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", now, nullable=False), sa.Column("used_at", now), sa.Column("created_at", now, nullable=False),
        sa.CheckConstraint("action IN ('verify','reset')", name="ck_email_actions_action"))
    op.create_index("ix_email_actions_user_id","email_actions",["user_id"])
    op.create_table("two_factor_secrets",
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("secret_encrypted", sa.String(128), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", now, nullable=False))

def downgrade() -> None:
    for name in ("two_factor_secrets","email_actions","voice_rooms","app_notifications","server_invites","server_permissions","attachments","direct_messages","direct_conversations","friend_requests","user_profiles"):
        op.drop_table(name)
