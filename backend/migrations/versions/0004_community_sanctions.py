"""Add community messaging and enforceable user sanctions.

Revision ID: 0004_community_sanctions
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_community_sanctions"
down_revision = "0003_moderation_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "servers",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("owner_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False, server_default=""),
        sa.Column("visibility", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("visibility IN ('public', 'private', 'request')", name="ck_servers_visibility"),
    )
    op.create_index("ix_servers_visibility", "servers", ["visibility"])
    op.create_table(
        "server_members",
        sa.Column("server_id", sa.CHAR(36), sa.ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.String(20), nullable=False, server_default="member"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_server_members_user_id", "server_members", ["user_id"])
    op.create_table(
        "messages",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("server_id", sa.CHAR(36), sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("content", sa.String(10000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_messages_server_id", "messages", ["server_id"])
    op.create_table(
        "user_sanctions",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("target_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("moderator_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("sanction_type", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(2000), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("sanction_type IN ('warning', 'remove_message', 'temporary_restriction', 'temporary_ban', 'permanent_ban')", name="ck_user_sanctions_type"),
    )
    op.create_index("ix_user_sanctions_target_user_id", "user_sanctions", ["target_user_id"])
    op.add_column("reports", sa.Column("target_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True))
    op.add_column("moderation_actions", sa.Column("target_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True))


def downgrade() -> None:
    op.drop_column("moderation_actions", "target_user_id")
    op.drop_column("reports", "target_user_id")
    op.drop_index("ix_user_sanctions_target_user_id", table_name="user_sanctions")
    op.drop_table("user_sanctions")
    op.drop_index("ix_messages_server_id", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_server_members_user_id", table_name="server_members")
    op.drop_table("server_members")
    op.drop_index("ix_servers_visibility", table_name="servers")
    op.drop_table("servers")
