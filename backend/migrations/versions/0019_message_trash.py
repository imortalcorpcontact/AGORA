"""Add retention-limited moderation message trash."""
import sqlalchemy as sa
from alembic import op

revision = "0019_message_trash"
down_revision = "0018_platform_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "message_trash",
        sa.Column("id", sa.CHAR(36), primary_key=True),
        sa.Column("message_id", sa.CHAR(36), nullable=False),
        sa.Column("server_id", sa.CHAR(36), nullable=False),
        sa.Column("author_user_id", sa.CHAR(36), nullable=False),
        sa.Column("content", sa.String(10000), nullable=False),
        sa.Column("deleted_by", sa.CHAR(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purge_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_message_trash_message_id", "message_trash", ["message_id"])
    op.create_index("ix_message_trash_server_id", "message_trash", ["server_id"])


def downgrade():
    op.drop_table("message_trash")
