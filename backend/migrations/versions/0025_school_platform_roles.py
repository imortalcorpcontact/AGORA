"""Allow official school roles in platform role assignments."""
from alembic import op

revision = "0025_school_platform_roles"
down_revision = "0024_workspace_forum"
branch_labels = None
depends_on = None

ROLE_CHECK = (
    "role IN ('moderator', 'admin', 'founder', 'teacher', 'cpe', "
    "'school_admin', 'school_staff', 'parent')"
)


def upgrade():
    with op.batch_alter_table("platform_roles") as batch_op:
        batch_op.drop_constraint("ck_platform_roles_role", type_="check")
        batch_op.create_check_constraint("ck_platform_roles_role", ROLE_CHECK)


def downgrade():
    with op.batch_alter_table("platform_roles") as batch_op:
        batch_op.drop_constraint("ck_platform_roles_role", type_="check")
        batch_op.create_check_constraint(
            "ck_platform_roles_role",
            "role IN ('moderator', 'admin', 'founder')",
        )
