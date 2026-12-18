"""Add classrooms, delegates, boosts, cash appointments and premium profile features."""
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op

revision = "0011_agora_extended_features"
down_revision = "0010_school_card_verification"
branch_labels = None
depends_on = None

def upgrade() -> None:
    uid = sa.CHAR(36)
    op.create_table("classrooms",
        sa.Column("id", uid, primary_key=True), sa.Column("establishment", sa.String(120), nullable=False),
        sa.Column("school_year", sa.String(9), nullable=False), sa.Column("grade", sa.String(20), nullable=False),
        sa.Column("section", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("establishment", "school_year", "grade", "section", name="uq_classroom_identity"))
    classroom_rows = sa.table(
        "classrooms",
        sa.column("id", sa.CHAR(36)),
        sa.column("establishment", sa.String(120)),
        sa.column("school_year", sa.String(9)),
        sa.column("grade", sa.String(20)),
        sa.column("section", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(classroom_rows, [
        {
            "id": str(uuid5(NAMESPACE_URL, f"agora:2026-2027:{grade}:{section}")),
            "establishment": "Établissement AGORA",
            "school_year": "2026-2027",
            "grade": grade,
            "section": section,
            "created_at": datetime(2026, 12, 18, tzinfo=timezone.utc),
        }
        for grade in ("6e", "5e", "4e", "3e", "2nde", "1re", "Terminale")
        for section in range(1, 5)
    ])
    op.create_table("class_enrollments",
        sa.Column("id", uid, primary_key=True), sa.Column("classroom_id", uid, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("school_year", sa.String(9), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "school_year", name="uq_class_enrollment_year"))
    op.create_index("ix_class_enrollments_classroom_id", "class_enrollments", ["classroom_id"])
    op.create_index("ix_class_enrollments_user_id", "class_enrollments", ["user_id"])
    op.create_table("class_delegates",
        sa.Column("id", uid, primary_key=True), sa.Column("classroom_id", uid, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assigned_by", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("classroom_id", "user_id", name="uq_class_delegate"))
    op.create_index("ix_class_delegates_classroom_id", "class_delegates", ["classroom_id"])
    op.create_table("class_messages",
        sa.Column("id", uid, primary_key=True), sa.Column("classroom_id", uid, sa.ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("content", sa.String(4000), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_class_messages_classroom_id", "class_messages", ["classroom_id"])
    op.create_table("server_boosts",
        sa.Column("id", uid, primary_key=True), sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint("server_id", "user_id", name="uq_server_boost_user"))
    op.create_index("ix_server_boosts_server_id", "server_boosts", ["server_id"])
    op.create_index("ix_server_boosts_user_id", "server_boosts", ["user_id"])
    op.create_table("subscriptions",
        sa.Column("id", uid, primary_key=True), sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan", sa.String(32), nullable=False), sa.Column("status", sa.String(20), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending_payment','active','expired','cancelled')", name="ck_subscriptions_status"))
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_table("cash_appointments",
        sa.Column("id", uid, primary_key=True), sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subscription_id", uid, sa.ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("preferred_at", sa.DateTime(timezone=True), nullable=True), sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False), sa.Column("payment_status", sa.String(12), nullable=False),
        sa.Column("staff_note", sa.String(500), nullable=False, server_default=""), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('requested','confirmed','completed','cancelled')", name="ck_cash_appointments_status"))
    op.create_index("ix_cash_appointments_user_id", "cash_appointments", ["user_id"])
    op.create_table("profile_appearances",
        sa.Column("user_id", uid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("accent_color", sa.String(7), nullable=False, server_default="#8275d8"),
        sa.Column("background_color", sa.String(7), nullable=False, server_default="#17171c"),
        sa.Column("text_color", sa.String(7), nullable=False, server_default="#ececf0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.add_column("profile_appearances", sa.Column("avatar_gif_key", sa.String(128), nullable=True))
    op.add_column("profile_appearances", sa.Column("banner_gif_key", sa.String(128), nullable=True))
    op.create_table("server_word_filters",
        sa.Column("id", uid, primary_key=True), sa.Column("server_id", uid, sa.ForeignKey("servers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("word", sa.String(80), nullable=False), sa.Column("normalized_word", sa.String(80), nullable=False),
        sa.Column("created_by", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.UniqueConstraint("server_id", "normalized_word", name="uq_server_word_filter"))
    op.create_index("ix_server_word_filters_server_id", "server_word_filters", ["server_id"])
    op.create_table("study_resources",
        sa.Column("id", uid, primary_key=True), sa.Column("author_user_id", uid, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(140), nullable=False), sa.Column("subject", sa.String(80), nullable=False),
        sa.Column("grade", sa.String(20), nullable=False), sa.Column("description", sa.String(1200), nullable=False),
        sa.Column("resource_url", sa.String(1000), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_study_resources_author_user_id", "study_resources", ["author_user_id"])

def downgrade() -> None:
    op.drop_column("profile_appearances", "banner_gif_key")
    op.drop_column("profile_appearances", "avatar_gif_key")
    for name in ("study_resources", "server_word_filters", "profile_appearances", "cash_appointments", "subscriptions", "server_boosts", "class_messages", "class_delegates", "class_enrollments", "classrooms"):
        op.drop_table(name)
