# ruff: noqa: I001
"""Add platform audit events for founder moderation actions."""

from alembic import op
import sqlalchemy as sa

revision = "0017_platform_audit_events"
down_revision = "0016_server_roles_channel_permissions"
branch_labels = None
depends_on = None

ID = sa.CHAR(length=36)


def upgrade() -> None:
    op.create_table(
        "platform_audit_events",
        sa.Column("id", ID, primary_key=True),
        sa.Column("actor_user_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("target_user_id", ID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_message_id", ID, nullable=True),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False, server_default=""),
        sa.Column("details", sa.String(3000), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_audit_events_actor_user_id", "platform_audit_events", ["actor_user_id"])
    op.create_index("ix_platform_audit_events_target_user_id", "platform_audit_events", ["target_user_id"])
    op.create_index("ix_platform_audit_events_target_message_id", "platform_audit_events", ["target_message_id"])
    op.create_index("ix_platform_audit_events_event_type", "platform_audit_events", ["event_type"])
    op.create_index("ix_platform_audit_events_created_at", "platform_audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("platform_audit_events")
