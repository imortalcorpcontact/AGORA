"""Persist authentication rate limits and confirmed cash appointment slots."""
from alembic import op
import sqlalchemy as sa

revision = "0013_security_rate_limits_and_appointment_slots"
down_revision = "0012_premium_file_capacity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "security_rate_limits",
        sa.Column("key", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index(
        "ix_security_rate_limits_window_started_at",
        "security_rate_limits",
        ["window_started_at"],
    )
    op.add_column(
        "cash_appointments",
        sa.Column("confirmed_for", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("cash_appointments", "confirmed_for")
    op.drop_index("ix_security_rate_limits_window_started_at", table_name="security_rate_limits")
    op.drop_table("security_rate_limits")
