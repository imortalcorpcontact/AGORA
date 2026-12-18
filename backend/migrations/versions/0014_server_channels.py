"""Add text channels and attach messages to channels."""
from alembic import op
import sqlalchemy as sa

revision = "0014_server_channels"
down_revision = "0013_admin_boost_quantities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "server_channels",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("server_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("channel_type", sa.String(length=8), nullable=False),
        sa.Column("created_by", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("channel_type IN ('text','voice')", name="ck_server_channels_type"),
        sa.UniqueConstraint("server_id", "name", "channel_type", name="uq_server_channel_name_type"),
        sa.ForeignKeyConstraint(["server_id"], ["servers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_server_channels_server_id", "server_channels", ["server_id"])
    op.add_column("messages", sa.Column("channel_id", sa.String(length=36), nullable=True))
    op.create_foreign_key(
        "fk_messages_channel_id_server_channels",
        "messages",
        "server_channels",
        ["channel_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_messages_channel_id", "messages", ["channel_id"])


def downgrade() -> None:
    op.drop_index("ix_messages_channel_id", table_name="messages")
    op.drop_constraint("fk_messages_channel_id_server_channels", "messages", type_="foreignkey")
    op.drop_column("messages", "channel_id")
    op.drop_index("ix_server_channels_server_id", table_name="server_channels")
    op.drop_table("server_channels")
