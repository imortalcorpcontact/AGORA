"""Persist requested school roles for staff account applications."""

import sqlalchemy as sa
from alembic import op

revision = "0026_staff_registration"
down_revision = "0025_school_platform_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("requested_role", sa.String(length=24), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "requested_role")
