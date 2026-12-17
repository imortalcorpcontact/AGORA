"""Add message reports and moderation records.

Revision ID: 0002_reporting
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_reporting"
down_revision = "0001_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_roles",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('moderator', 'admin', 'founder')", name="ck_platform_roles_role"),
        sa.UniqueConstraint("user_id", "role", name="uq_platform_roles_user_role"),
    )
    op.create_index("ix_platform_roles_user_id", "platform_roles", ["user_id"])

    op.create_table(
        "reports",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("reporter_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("message_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("description", sa.String(2000), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="received"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('received', 'reviewing', 'action_taken', 'dismissed')", name="ck_reports_status"),
    )
    op.create_index("ix_reports_message_id", "reports", ["message_id"])
    op.create_index("ix_reports_reporter_user_id", "reports", ["reporter_user_id"])

    op.create_table(
        "report_evidence",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("report_id", sa.CHAR(36), sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("storage_key", sa.String(128), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(32), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("byte_size > 0 AND byte_size <= 5242880", name="ck_report_evidence_size"),
    )
    op.create_index("ix_report_evidence_report_id", "report_evidence", ["report_id"])

    op.create_table(
        "moderation_actions",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("report_id", sa.CHAR(36), sa.ForeignKey("reports.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("moderator_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action_type", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(2000), nullable=False),
        sa.Column("duration_hours", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("duration_hours IS NULL OR duration_hours BETWEEN 1 AND 8760", name="ck_moderation_action_duration"),
    )

    op.create_table(
        "moderation_audit_log",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("actor_user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("report_id", sa.CHAR(36), sa.ForeignKey("reports.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("details", sa.String(2000), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("moderation_audit_log")
    op.drop_table("moderation_actions")
    op.drop_index("ix_report_evidence_report_id", table_name="report_evidence")
    op.drop_table("report_evidence")
    op.drop_index("ix_reports_reporter_user_id", table_name="reports")
    op.drop_index("ix_reports_message_id", table_name="reports")
    op.drop_table("reports")
    op.drop_index("ix_platform_roles_user_id", table_name="platform_roles")
    op.drop_table("platform_roles")
