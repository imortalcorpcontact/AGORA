"""Add server directory category and tags metadata."""
from alembic import op
import sqlalchemy as sa

revision = "0009_server_directory_metadata"
down_revision = "0008_single_use_login_challenges"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("servers", sa.Column("category", sa.String(length=80), nullable=False, server_default=""))
    op.add_column("servers", sa.Column("subcategory", sa.String(length=100), nullable=False, server_default=""))
    op.add_column("servers", sa.Column("tags", sa.String(length=500), nullable=False, server_default=""))

def downgrade() -> None:
    op.drop_column("servers", "tags")
    op.drop_column("servers", "subcategory")
    op.drop_column("servers", "category")
