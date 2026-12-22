"""Add class polls and collaborative study tasks."""
import sqlalchemy as sa
from alembic import op

revision = "0023_workspace_polls_tasks"
down_revision = "0022_login_attempt_throttling"
branch_labels = None
depends_on = None

ID = sa.CHAR(36)
DT = sa.DateTime(timezone=True)


def upgrade():
    op.create_table(
        "workspace_polls",
        sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("options_json", sa.String(4000), nullable=False),
        sa.Column("ends_at", DT, nullable=True),
        sa.Column("created_at", DT, nullable=False),
    )
    op.create_index("ix_workspace_polls_classroom_id", "workspace_polls", ["classroom_id"])

    op.create_table(
        "workspace_poll_votes",
        sa.Column("id", ID, primary_key=True),
        sa.Column("poll_id", ID, sa.ForeignKey("workspace_polls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("option_index", sa.Integer(), nullable=False),
        sa.Column("created_at", DT, nullable=False),
        sa.UniqueConstraint("poll_id", "user_id", name="uq_workspace_poll_vote"),
    )
    op.create_index("ix_workspace_poll_votes_poll_id", "workspace_poll_votes", ["poll_id"])
    op.create_index("ix_workspace_poll_votes_user_id", "workspace_poll_votes", ["user_id"])

    op.create_table(
        "study_tasks",
        sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.String(2000), nullable=False),
        sa.Column("due_at", DT, nullable=True),
        sa.Column("created_at", DT, nullable=False),
    )
    op.create_index("ix_study_tasks_classroom_id", "study_tasks", ["classroom_id"])

    op.create_table(
        "study_task_completions",
        sa.Column("id", ID, primary_key=True),
        sa.Column("task_id", ID, sa.ForeignKey("study_tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("completed_at", DT, nullable=False),
        sa.UniqueConstraint("task_id", "user_id", name="uq_study_task_completion"),
    )
    op.create_index("ix_study_task_completions_task_id", "study_task_completions", ["task_id"])
    op.create_index("ix_study_task_completions_user_id", "study_task_completions", ["user_id"])


def downgrade():
    op.drop_index("ix_study_task_completions_user_id", table_name="study_task_completions")
    op.drop_index("ix_study_task_completions_task_id", table_name="study_task_completions")
    op.drop_table("study_task_completions")
    op.drop_index("ix_study_tasks_classroom_id", table_name="study_tasks")
    op.drop_table("study_tasks")
    op.drop_index("ix_workspace_poll_votes_user_id", table_name="workspace_poll_votes")
    op.drop_index("ix_workspace_poll_votes_poll_id", table_name="workspace_poll_votes")
    op.drop_table("workspace_poll_votes")
    op.drop_index("ix_workspace_polls_classroom_id", table_name="workspace_polls")
    op.drop_table("workspace_polls")
