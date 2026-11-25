"""Add the protected patient-detail permission.

Revision ID: 0010_patient_details_permission
Revises: 0009_appointment_clinical_actions
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_patient_details_permission"
down_revision: Union[str, None] = "0009_appt_clinical_actions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String), sa.column("description", sa.String))
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    connection.execute(permissions.insert().values(key="patients:details", description="Read detailed patient clinical data"))
    permission_id = connection.execute(sa.select(permissions.c.id).where(permissions.c.key == "patients:details")).scalar_one()
    role_ids = connection.execute(sa.select(roles.c.id).where(roles.c.name.in_(("Administrator", "Physician")))).scalars().all()
    for role_id in role_ids:
        connection.execute(role_permissions.insert().values(role_id=role_id, permission_id=permission_id))


def downgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("permission_id", sa.Integer))
    permission_id = connection.execute(sa.select(permissions.c.id).where(permissions.c.key == "patients:details")).scalar_one_or_none()
    if permission_id is not None:
        connection.execute(role_permissions.delete().where(role_permissions.c.permission_id == permission_id))
        connection.execute(permissions.delete().where(permissions.c.id == permission_id))
