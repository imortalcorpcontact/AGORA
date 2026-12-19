"""Allow administrator-granted boost quantities."""
import sqlalchemy as sa
from alembic import op

revision = "0013_admin_boost_quantities"
down_revision = "0012_premium_file_capacity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "server_boosts",
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
    )
    op.alter_column("server_boosts", "quantity", server_default=None)


def downgrade() -> None:
    op.drop_column("server_boosts", "quantity")
