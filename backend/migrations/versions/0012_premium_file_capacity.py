"""Increase attachment capacity for active AGORA Plus subscriptions."""
from alembic import op

revision = "0012_premium_file_capacity"
down_revision = "0011_agora_extended_features"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.drop_constraint("ck_attachments_size", "attachments", type_="check")
    op.create_check_constraint("ck_attachments_size", "attachments", "byte_size > 0 AND byte_size <= 104857600")

def downgrade() -> None:
    op.drop_constraint("ck_attachments_size", "attachments", type_="check")
    op.create_check_constraint("ck_attachments_size", "attachments", "byte_size > 0 AND byte_size <= 26214400")
