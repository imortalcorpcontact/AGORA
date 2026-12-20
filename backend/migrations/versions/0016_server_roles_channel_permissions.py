# ruff: noqa: I001
"""Add Discord-style server roles and channel overrides."""

from alembic import op
import sqlalchemy as sa

revision = "0016_server_roles_channel_permissions"
down_revision = "0015_school_card_20mb"
branch_labels = None
depends_on = None

ID = sa.CHAR(length=36)


def upgrade() -> None:
    op.create_table(
        "server_roles",
        sa.Column("id", ID, primary_key=True),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("color", sa.String(7), nullable=False, server_default="#99aab5"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("permissions", sa.String(4000), nullable=False, server_default="[]"),
        sa.Column("mentionable", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("hoist", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("server_id", "name", name="uq_server_role_name"),
    )
    op.create_index("ix_server_roles_server_id", "server_roles", ["server_id"])
    op.create_table(
        "server_member_roles",
        sa.Column("id", ID, primary_key=True),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", ID, sa.ForeignKey("server_roles.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("server_id", "user_id", "role_id", name="uq_server_member_role"),
    )
    op.create_index("ix_server_member_roles_server_id", "server_member_roles", ["server_id"])
    op.create_index("ix_server_member_roles_user_id", "server_member_roles", ["user_id"])
    op.create_index("ix_server_member_roles_role_id", "server_member_roles", ["role_id"])
    op.create_table(
        "server_channel_categories",
        sa.Column("id", ID, primary_key=True),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("server_id", "name", name="uq_server_channel_category_name"),
    )
    op.create_index("ix_server_channel_categories_server_id", "server_channel_categories", ["server_id"])
    op.create_table(
        "server_channel_configs",
        sa.Column("id", ID, primary_key=True),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel_id", ID, nullable=False),
        sa.Column("channel_type", sa.String(8), nullable=False),
        sa.Column("category_id", ID, sa.ForeignKey("server_channel_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("topic", sa.String(1024), nullable=False, server_default=""),
        sa.UniqueConstraint("server_id", "channel_id", "channel_type", name="uq_server_channel_config"),
    )
    op.create_index("ix_server_channel_configs_server_id", "server_channel_configs", ["server_id"])
    op.create_index("ix_server_channel_configs_channel_id", "server_channel_configs", ["channel_id"])
    op.create_table(
        "server_channel_permissions",
        sa.Column("id", ID, primary_key=True),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel_id", ID, nullable=False),
        sa.Column("channel_type", sa.String(8), nullable=False),
        sa.Column("target_type", sa.String(8), nullable=False),
        sa.Column("target_id", ID, nullable=False),
        sa.Column("allow_permissions", sa.String(4000), nullable=False, server_default="[]"),
        sa.Column("deny_permissions", sa.String(4000), nullable=False, server_default="[]"),
        sa.UniqueConstraint("server_id", "channel_id", "channel_type", "target_type", "target_id",
                            name="uq_server_channel_permission_target"),
    )
    op.create_index("ix_server_channel_permissions_server_id", "server_channel_permissions", ["server_id"])
    op.create_index("ix_server_channel_permissions_channel_id", "server_channel_permissions", ["channel_id"])


def downgrade() -> None:
    op.drop_table("server_channel_permissions")
    op.drop_table("server_channel_configs")
    op.drop_table("server_channel_categories")
    op.drop_table("server_member_roles")
    op.drop_table("server_roles")
