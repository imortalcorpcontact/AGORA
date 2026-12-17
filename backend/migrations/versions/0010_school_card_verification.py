"""Create private school card verification evidence."""

from alembic import op
import sqlalchemy as sa

revision = "0010_school_card_verification"
down_revision = "0009_server_directory_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "school_card_evidence",
        sa.Column("id", sa.CHAR(length=36), nullable=False),
        sa.Column("user_id", sa.CHAR(length=36), nullable=False),
        sa.Column("storage_key", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=32), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "byte_size > 0 AND byte_size <= 5242880",
            name="ck_school_card_evidence_size",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("user_id", name="uq_school_card_evidence_user"),
    )
    op.create_index(
        "ix_school_card_evidence_user_id",
        "school_card_evidence",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_school_card_evidence_user_id", table_name="school_card_evidence")
    op.drop_table("school_card_evidence")
