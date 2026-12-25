"""Поля истории участия, совместимые с вручную созданной таблицей в pgAdmin."""

from alembic import context, op
import sqlalchemy as sa

revision = "f140c8516f2e"
down_revision = "254fd2a06cbd"
branch_labels = None
depends_on = None

TABLE = "organization_memberships"
INDEX = "ix_memberships_user_status_organization"
ACTORS = ("created_by_user_id", "role_changed_by_user_id", "disabled_by_user_id")


def change_links(cascade: bool):
    for column, target in [("organization_id", "organizations"), ("user_id", "users")]:
        name = f"{TABLE}_{column}_fkey"
        op.drop_constraint(name, TABLE, type_="foreignkey")
        op.create_foreign_key(name, TABLE, target, [column], ["id"], ondelete="CASCADE" if cascade else None)


def upgrade() -> None:
    # Вручную созданная таблица уже содержит историю, ключи и составной индекс.
    if not context.is_offline_mode():
        existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLE)}
        if "joined_at" in existing:
            return

    for name in ACTORS:
        op.add_column(TABLE, sa.Column(name, sa.Integer()))
        op.create_foreign_key(f"fk_member_{name}", TABLE, "users", [name], ["id"])
    for name in ("joined_at", "updated_at"):
        op.add_column(TABLE, sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    for name in ("role_changed_at", "disabled_at"):
        op.add_column(TABLE, sa.Column(name, sa.DateTime(timezone=True)))
    op.add_column(TABLE, sa.Column("disable_reason_code", sa.String(80)))
    op.add_column(TABLE, sa.Column("membership_version", sa.Integer(), nullable=False, server_default="0"))
    op.execute(f"UPDATE {TABLE} SET joined_at = created_at, updated_at = created_at")
    op.create_index(INDEX, TABLE, ["user_id", "status", "organization_id"])
    op.drop_index("ix_memberships_user_id", table_name=TABLE)
    change_links(cascade=False)


def downgrade() -> None:
    # При откате сохраняем поля из исходной схемы пользователя.
    if not context.is_offline_mode():
        keys = {key["name"] for key in sa.inspect(op.get_bind()).get_foreign_keys(TABLE)}
        if "fk_member_created_by_user_id" not in keys:
            return
    change_links(cascade=True)
    op.drop_index(INDEX, table_name=TABLE)
    op.create_index("ix_memberships_user_id", TABLE, ["user_id"])
    for name in (*ACTORS, "joined_at", "updated_at", "role_changed_at", "disabled_at",
                 "membership_version", "disable_reason_code"):
        op.drop_column(TABLE, name)
