"""Persist the establishment confirmed during school verification."""

import sqlalchemy as sa
from alembic import op

revision = "0029_verified_user_establishment"
down_revision = "0028_server_establishment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("school_establishment", sa.String(length=120), nullable=False, server_default=""),
    )
    op.create_index("ix_users_school_establishment", "users", ["school_establishment"], unique=False)
    op.execute(
        """
        UPDATE users
        SET school_establishment = (
            SELECT classrooms.establishment
            FROM class_enrollments
            JOIN classrooms ON classrooms.id = class_enrollments.classroom_id
            WHERE class_enrollments.user_id = users.id
            ORDER BY class_enrollments.created_at DESC
            LIMIT 1
        )
        WHERE EXISTS (
            SELECT 1
            FROM class_enrollments
            JOIN classrooms ON classrooms.id = class_enrollments.classroom_id
            WHERE class_enrollments.user_id = users.id
        )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_users_school_establishment", table_name="users")
    op.drop_column("users", "school_establishment")
