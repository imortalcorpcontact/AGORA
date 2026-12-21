"""Persist short-lived login attempt counters for brute-force throttling."""
import sqlalchemy as sa
from alembic import op

revision = "0022_login_attempt_throttling"
down_revision = "0021_user_charter_acceptance"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_login_attempts_fingerprint_attempted_at",
        "login_attempts",
        ["fingerprint", "attempted_at"],
    )
    op.create_index("ix_login_attempts_attempted_at", "login_attempts", ["attempted_at"])


def downgrade():
    op.drop_index("ix_login_attempts_attempted_at", table_name="login_attempts")
    op.drop_index("ix_login_attempts_fingerprint_attempted_at", table_name="login_attempts")
    op.drop_table("login_attempts")
