"""Make Administrator clinical permissions read-only.

Revision ID: 0008_admin_clinical_read_only
Revises: 0007_drop_legacy_audit_events
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_admin_clinical_read_only"
down_revision: Union[str, None] = "0007_drop_legacy_audit_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CLINICAL_WRITE_KEYS = ("vitals:write", "consultations:write")


def upgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", sa.Integer),
        sa.column("key", sa.String),
    )
    roles = sa.table(
        "roles",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    role_permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )

    administrator_id = connection.execute(
        sa.select(roles.c.id).where(roles.c.name == "Administrator")
    ).scalar_one_or_none()
    if administrator_id is None:
        return

    write_permission_ids = sa.select(permissions.c.id).where(
        permissions.c.key.in_(CLINICAL_WRITE_KEYS)
    )
    connection.execute(
        role_permissions.delete().where(
            role_permissions.c.role_id == administrator_id,
            role_permissions.c.permission_id.in_(write_permission_ids),
        )
    )


def downgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", sa.Integer),
        sa.column("key", sa.String),
    )
    roles = sa.table(
        "roles",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    role_permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )

    administrator_id = connection.execute(
        sa.select(roles.c.id).where(roles.c.name == "Administrator")
    ).scalar_one_or_none()
    if administrator_id is None:
        return

    for permission_id in connection.execute(
        sa.select(permissions.c.id).where(permissions.c.key.in_(CLINICAL_WRITE_KEYS))
    ).scalars():
        association = connection.execute(
            sa.select(role_permissions.c.role_id).where(
                role_permissions.c.role_id == administrator_id,
                role_permissions.c.permission_id == permission_id,
            )
        ).first()
        if association is None:
            connection.execute(
                role_permissions.insert().values(
                    role_id=administrator_id,
                    permission_id=permission_id,
                )
            )
