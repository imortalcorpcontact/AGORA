# ruff: noqa: I001
"""Require verified email before staff account approval."""
from alembic import op
import sqlalchemy as sa
revision = "0007_email_verified_at"
down_revision = "0006_social_security"
branch_labels = None
depends_on = None
def upgrade() -> None:
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
def downgrade() -> None:
    op.drop_column("users", "email_verified_at")
