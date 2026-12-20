"""Add moderation, messaging and school workspace extensions."""
import sqlalchemy as sa
from alembic import op

revision = "0018_platform_workspace"
down_revision = "0017_platform_audit_events"
branch_labels = None
depends_on = None
ID = sa.CHAR(36)
DT = sa.DateTime(timezone=True)


def _table(name, *columns, **kwargs):
    op.create_table(name, *columns, **kwargs)


def upgrade():
    _table("deleted_account_records",
        sa.Column("id", ID, primary_key=True),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("former_username", sa.String(40), nullable=False),
        sa.Column("former_handle", sa.String(32), nullable=False),
        sa.Column("former_email", sa.String(320), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("deleted_by", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("deleted_at", DT, nullable=False))
    op.create_index("ix_deleted_account_records_user_id", "deleted_account_records", ["user_id"])

    _table("membership_snapshots",
        sa.Column("id", ID, primary_key=True),
        sa.Column("sanction_id", ID, sa.ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("joined_at", DT, nullable=False),
        sa.UniqueConstraint("sanction_id", "server_id", "user_id", name="uq_membership_snapshot"))
    op.create_index("ix_membership_snapshots_sanction_id", "membership_snapshots", ["sanction_id"])
    op.create_index("ix_membership_snapshots_user_id", "membership_snapshots", ["user_id"])

    _table("ip_bans",
        sa.Column("id", ID, primary_key=True), sa.Column("ip_hash", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("created_by", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("expires_at", DT), sa.Column("revoked_at", DT), sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_ip_bans_ip_hash", "ip_bans", ["ip_hash"])

    _table("moderation_appeals",
        sa.Column("id", ID, primary_key=True),
        sa.Column("sanction_id", ID, sa.ForeignKey("user_sanctions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message", sa.String(2000), nullable=False), sa.Column("status", sa.String(16), nullable=False),
        sa.Column("staff_response", sa.String(2000), nullable=False),
        sa.Column("reviewed_by", ID, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", DT, nullable=False), sa.Column("reviewed_at", DT),
        sa.UniqueConstraint("sanction_id", "user_id", name="uq_moderation_appeal_sanction_user"))
    op.create_index("ix_moderation_appeals_user_id", "moderation_appeals", ["user_id"])

    _table("message_reactions", sa.Column("id", ID, primary_key=True),
        sa.Column("message_id", ID, sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("emoji", sa.String(16), nullable=False), sa.Column("created_at", DT, nullable=False),
        sa.UniqueConstraint("message_id", "user_id", "emoji", name="uq_message_reaction"))
    op.create_index("ix_message_reactions_message_id", "message_reactions", ["message_id"])
    op.create_index("ix_message_reactions_user_id", "message_reactions", ["user_id"])

    _table("message_pins", sa.Column("id", ID, primary_key=True),
        sa.Column("message_id", ID, sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("server_id", ID, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pinned_by", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", DT, nullable=False), sa.UniqueConstraint("message_id", name="uq_message_pin"))
    op.create_index("ix_message_pins_server_id", "message_pins", ["server_id"])

    _table("message_replies", sa.Column("id", ID, primary_key=True),
        sa.Column("message_id", ID, sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reply_to_message_id", ID, sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("message_id", name="uq_message_reply"))

    _table("message_drafts", sa.Column("id", ID, primary_key=True),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel_id", ID, sa.ForeignKey("server_channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.String(10000), nullable=False), sa.Column("updated_at", DT, nullable=False),
        sa.UniqueConstraint("user_id", "channel_id", name="uq_message_draft_user_channel"))
    op.create_index("ix_message_drafts_user_id", "message_drafts", ["user_id"])

    _table("calendar_events", sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE")),
        sa.Column("title", sa.String(120), nullable=False), sa.Column("description", sa.String(2000), nullable=False),
        sa.Column("starts_at", DT, nullable=False), sa.Column("ends_at", DT),
        sa.Column("kind", sa.String(24), nullable=False), sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_calendar_events_classroom_id", "calendar_events", ["classroom_id"])

    _table("timetable_entries", sa.Column("id", ID, primary_key=True),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weekday", sa.Integer, nullable=False), sa.Column("starts_at", sa.String(5), nullable=False),
        sa.Column("ends_at", sa.String(5), nullable=False), sa.Column("subject", sa.String(80), nullable=False),
        sa.Column("room", sa.String(40), nullable=False))
    op.create_index("ix_timetable_entries_user_id", "timetable_entries", ["user_id"])

    _table("study_resources", sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE")),
        sa.Column("subject", sa.String(80), nullable=False), sa.Column("grade", sa.String(20), nullable=False),
        sa.Column("title", sa.String(120), nullable=False), sa.Column("description", sa.String(1200), nullable=False),
        sa.Column("resource_url", sa.String(1000), nullable=False), sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_study_resources_classroom_id", "study_resources", ["classroom_id"])

    _table("study_quizzes", sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE")),
        sa.Column("subject", sa.String(80), nullable=False), sa.Column("title", sa.String(120), nullable=False),
        sa.Column("questions_json", sa.String(20000), nullable=False), sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_study_quizzes_classroom_id", "study_quizzes", ["classroom_id"])

    _table("study_groups", sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("classroom_id", ID, sa.ForeignKey("classrooms.id", ondelete="CASCADE")),
        sa.Column("name", sa.String(100), nullable=False), sa.Column("subject", sa.String(80), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False), sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_study_groups_classroom_id", "study_groups", ["classroom_id"])

    _table("study_group_members", sa.Column("id", ID, primary_key=True),
        sa.Column("group_id", ID, sa.ForeignKey("study_groups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", DT, nullable=False),
        sa.UniqueConstraint("group_id", "user_id", name="uq_study_group_member"))
    op.create_index("ix_study_group_members_group_id", "study_group_members", ["group_id"])
    op.create_index("ix_study_group_members_user_id", "study_group_members", ["user_id"])

    _table("community_events", sa.Column("id", ID, primary_key=True),
        sa.Column("creator_id", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False), sa.Column("description", sa.String(2000), nullable=False),
        sa.Column("starts_at", DT, nullable=False), sa.Column("location", sa.String(160), nullable=False),
        sa.Column("capacity", sa.Integer), sa.Column("created_at", DT, nullable=False))

    _table("event_rsvps", sa.Column("id", ID, primary_key=True),
        sa.Column("event_id", ID, sa.ForeignKey("community_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", DT, nullable=False),
        sa.UniqueConstraint("event_id", "user_id", name="uq_event_rsvp"))
    op.create_index("ix_event_rsvps_event_id", "event_rsvps", ["event_id"])
    op.create_index("ix_event_rsvps_user_id", "event_rsvps", ["user_id"])

    _table("user_badges", sa.Column("id", ID, primary_key=True),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("badge_key", sa.String(40), nullable=False), sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("awarded_by", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", DT, nullable=False), sa.UniqueConstraint("user_id", "badge_key", name="uq_user_badge"))
    op.create_index("ix_user_badges_user_id", "user_badges", ["user_id"])

    _table("platform_settings", sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.String(1000), nullable=False),
        sa.Column("updated_by", ID, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("updated_at", DT, nullable=False))

    _table("spam_events", sa.Column("id", ID, primary_key=True),
        sa.Column("user_id", ID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False), sa.Column("details", sa.String(500), nullable=False),
        sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_spam_events_user_id", "spam_events", ["user_id"])


def downgrade():
    for table in ["spam_events", "platform_settings", "user_badges", "event_rsvps", "community_events",
                  "study_group_members", "study_groups", "study_quizzes", "study_resources", "timetable_entries",
                  "calendar_events", "message_drafts", "message_replies", "message_pins", "message_reactions",
                  "moderation_appeals", "ip_bans", "membership_snapshots", "deleted_account_records"]:
        op.drop_table(table)
