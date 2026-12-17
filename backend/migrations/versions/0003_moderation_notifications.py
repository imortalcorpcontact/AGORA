"""Add internal moderation notifications.

Revision ID: 0003_moderation_notifications
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_moderation_notifications"
down_revision = "0002_reporting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "moderation_notifications",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column(
            "recipient_user_id",
            sa.CHAR(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "report_id",
            sa.CHAR(36),
            sa.ForeignKey("reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_moderation_notifications_recipient_user_id",
        "moderation_notifications",
        ["recipient_user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_moderation_notifications_recipient_user_id",
        table_name="moderation_notifications",
    )
    op.drop_table("moderation_notifications")
