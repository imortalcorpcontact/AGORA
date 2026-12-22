"""Store configurable server join questions and applicant answers."""

import sqlalchemy as sa
from alembic import op

revision = "0027_server_join_questionnaires"
down_revision = "0026_staff_registration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("servers", sa.Column("join_questions_json", sa.String(length=4000), nullable=False, server_default="[]"))
    op.add_column("server_join_requests", sa.Column("answers_json", sa.String(length=8000), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("server_join_requests", "answers_json")
    op.drop_column("servers", "join_questions_json")
