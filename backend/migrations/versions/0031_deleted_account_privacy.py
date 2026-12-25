"""Remove archived emails and preserve former avatar references."""

import sqlalchemy as sa
from alembic import op

revision = "0031_deleted_account_privacy"
down_revision = "0030_server_custom_emojis"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("deleted_account_records", "former_email")
    op.add_column(
        "deleted_account_records",
        sa.Column(
            "former_avatar_attachment_id",
            sa.CHAR(36),
            sa.ForeignKey("attachments.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("deleted_account_records", "former_avatar_attachment_id")
    op.add_column(
        "deleted_account_records",
        sa.Column("former_email", sa.String(320), nullable=True),
    )
