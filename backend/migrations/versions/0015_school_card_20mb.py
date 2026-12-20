"""Increase school card evidence size limit to 20 MiB."""

from alembic import op

revision = "0015_school_card_20mb"
down_revision = "0014_server_channels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_school_card_evidence_size", "school_card_evidence", type_="check")
    op.create_check_constraint(
        "ck_school_card_evidence_size",
        "school_card_evidence",
        "byte_size > 0 AND byte_size <= 20971520",
    )


def downgrade() -> None:
    op.drop_constraint("ck_school_card_evidence_size", "school_card_evidence", type_="check")
    op.create_check_constraint(
        "ck_school_card_evidence_size",
        "school_card_evidence",
        "byte_size > 0 AND byte_size <= 5242880",
    )
