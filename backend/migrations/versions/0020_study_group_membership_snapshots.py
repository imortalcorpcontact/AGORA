"""Preserve study-group memberships across account bans."""
import sqlalchemy as sa
from alembic import op

revision = "0020_study_group_membership_snapshots"
down_revision = "0019_message_trash"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "study_group_membership_snapshots",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("sanction_id", sa.CHAR(36), sa.ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("group_id", sa.CHAR(36), sa.ForeignKey("study_groups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("sanction_id", "group_id", "user_id", name="uq_study_group_membership_snapshot"),
    )
    op.create_index("ix_study_group_membership_snapshots_sanction_id", "study_group_membership_snapshots", ["sanction_id"])
    op.create_index("ix_study_group_membership_snapshots_user_id", "study_group_membership_snapshots", ["user_id"])


def downgrade():
    op.drop_table("study_group_membership_snapshots")
