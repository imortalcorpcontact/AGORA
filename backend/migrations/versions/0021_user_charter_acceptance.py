"""Persist acceptance of the AGORA community charter."""
import sqlalchemy as sa
from alembic import op

revision = "0021_user_charter_acceptance"
down_revision = "0020_study_group_membership_snapshots"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_charter_acceptances",
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("user_charter_acceptances")
