"""Associate community servers with their verified establishment."""

import sqlalchemy as sa
from alembic import op

revision = "0028_server_establishment"
down_revision = "0027_server_join_questionnaires"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "servers",
        sa.Column("school_establishment", sa.String(length=120), nullable=False, server_default=""),
    )
    op.create_index(
        "ix_servers_school_establishment",
        "servers",
        ["school_establishment"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_servers_school_establishment", table_name="servers")
    op.drop_column("servers", "school_establishment")
