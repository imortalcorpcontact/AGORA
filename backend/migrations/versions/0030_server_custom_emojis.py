"""Add custom emoji assets scoped to servers."""

import sqlalchemy as sa
from alembic import op

revision = "0030_server_custom_emojis"
down_revision = "0029_verified_user_establishment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uid = sa.CHAR(36)
    op.create_table(
        "server_emojis",
        sa.Column("id", uid, primary_key=True),
        sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attachment_id", uid, sa.ForeignKey("attachments.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("name", sa.String(32), nullable=False),
        sa.Column("creator_user_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("server_id", "name", name="uq_server_emoji_name"),
        sa.CheckConstraint("name ~ '^[a-z0-9_]{2,32}$'", name="ck_server_emoji_name"),
    )
    op.create_index("ix_server_emojis_server_id", "server_emojis", ["server_id"])


def downgrade() -> None:
    op.drop_index("ix_server_emojis_server_id", table_name="server_emojis")
    op.drop_table("server_emojis")
