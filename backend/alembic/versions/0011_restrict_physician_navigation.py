"""Restrict Physician navigation permissions to appointment-scoped work.

Revision ID: 0011_restrict_physician_navigation
Revises: 0010_patient_details_permission
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_physician_scope"
down_revision: Union[str, None] = "0010_patient_details_permission"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    physician_id = connection.execute(sa.select(roles.c.id).where(roles.c.name == "Physician")).scalar_one_or_none()
    restricted_ids = connection.execute(sa.select(permissions.c.id).where(permissions.c.key.in_(("patients:read", "staff:read")))).scalars().all()
    if physician_id is not None and restricted_ids:
        connection.execute(role_permissions.delete().where(role_permissions.c.role_id == physician_id, role_permissions.c.permission_id.in_(restricted_ids)))


def downgrade() -> None:
    connection = op.get_bind()
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    physician_id = connection.execute(sa.select(roles.c.id).where(roles.c.name == "Physician")).scalar_one_or_none()
    permission_ids = connection.execute(sa.select(permissions.c.id).where(permissions.c.key.in_(("patients:read", "staff:read")))).scalars().all()
    if physician_id is not None:
        for permission_id in permission_ids:
            existing = connection.execute(sa.select(role_permissions.c.role_id).where(role_permissions.c.role_id == physician_id, role_permissions.c.permission_id == permission_id)).first()
            if existing is None:
                connection.execute(role_permissions.insert().values(role_id=physician_id, permission_id=permission_id))
