"""Add school forum topics and replies."""
import sqlalchemy as sa
from alembic import op

revision = "0024_workspace_forum"
down_revision = "0023_workspace_polls_tasks"
branch_labels = None
depends_on = None

ID = sa.CHAR(36)
DT = sa.DateTime(timezone=True)


def upgrade():
    op.create_table(
        "forum_topics",
        sa.Column("id", ID, primary_key=True),
        sa.Column("author_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("content", sa.String(12000), nullable=False),
        sa.Column("category", sa.String(40), nullable=False, server_default="Général"),
        sa.Column("tags_json", sa.String(1200), nullable=False, server_default="[]"),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", DT, nullable=False),
        sa.Column("updated_at", DT, nullable=False),
    )
    op.create_index("ix_forum_topics_author_id", "forum_topics", ["author_id"])
    op.create_index("ix_forum_topics_classroom_id", "forum_topics", ["classroom_id"])
    op.create_table(
        "forum_replies",
        sa.Column("id", ID, primary_key=True),
        sa.Column("topic_id", ID, sa.ForeignKey("forum_topics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("content", sa.String(8000), nullable=False),
        sa.Column("created_at", DT, nullable=False),
    )
    op.create_index("ix_forum_replies_topic_id", "forum_replies", ["topic_id"])
    op.create_index("ix_forum_replies_author_id", "forum_replies", ["author_id"])


def downgrade():
    op.drop_index("ix_forum_replies_author_id", table_name="forum_replies")
    op.drop_index("ix_forum_replies_topic_id", table_name="forum_replies")
    op.drop_table("forum_replies")
    op.drop_index("ix_forum_topics_classroom_id", table_name="forum_topics")
    op.drop_index("ix_forum_topics_author_id", table_name="forum_topics")
    op.drop_table("forum_topics")
