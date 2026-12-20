"""Add support, suggestions and moderated server join requests.

Revision ID: 0005_support_suggestions
"""
import sqlalchemy as sa
from alembic import op

revision = "0005_support_suggestions"
down_revision = "0004_community_sanctions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_messages",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("conversation_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("body", sa.String(4000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_support_messages_conversation_user_id", "support_messages", ["conversation_user_id"])
    op.create_table(
        "suggestions",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("author_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("description", sa.String(4000), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="received"),
        sa.Column("staff_response", sa.String(2000), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('received', 'reviewing', 'accepted', 'in_development', 'completed', 'rejected')", name="ck_suggestions_status"),
        sa.CheckConstraint("category IN ('subject', 'feature', 'improvement', 'design', 'bug', 'other')", name="ck_suggestions_category"),
    )
    op.create_index("ix_suggestions_author_user_id", "suggestions", ["author_user_id"])
    op.create_table(
        "suggestion_votes",
        sa.Column("suggestion_id", sa.CHAR(36), sa.ForeignKey("suggestions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "server_join_requests",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("server_id", sa.CHAR(36), sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_server_join_requests_status"),
        sa.UniqueConstraint("server_id", "user_id", name="uq_server_join_requests_server_user"),
    )
    op.create_index("ix_server_join_requests_server_id", "server_join_requests", ["server_id"])
    op.create_index("ix_server_join_requests_user_id", "server_join_requests", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_server_join_requests_user_id", table_name="server_join_requests")
    op.drop_index("ix_server_join_requests_server_id", table_name="server_join_requests")
    op.drop_table("server_join_requests")
    op.drop_table("suggestion_votes")
    op.drop_index("ix_suggestions_author_user_id", table_name="suggestions")
    op.drop_table("suggestions")
    op.drop_index("ix_support_messages_conversation_user_id", table_name="support_messages")
    op.drop_table("support_messages")
