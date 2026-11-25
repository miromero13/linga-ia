"""Scope clinical records to appointments and add reschedule reasons.

Revision ID: 0009_appointment_clinical_actions
Revises: 0008_admin_clinical_read_only
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_appt_clinical_actions"
down_revision: Union[str, None] = "0008_admin_clinical_read_only"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("appointments", sa.Column("reschedule_reason", sa.String(length=500), nullable=True))
    op.add_column("vital_signs", sa.Column("appointment_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_vital_signs_appointment_id", "vital_signs", "appointments", ["appointment_id"], ["id"])
    op.create_index("ix_vital_signs_appointment_id", "vital_signs", ["appointment_id"], unique=False)
    op.create_index("uq_vital_signs_appointment_id", "vital_signs", ["appointment_id"], unique=True)
    op.create_index("uq_consultations_appointment_id", "consultations", ["appointment_id"], unique=True)

    connection = op.get_bind()
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    nurse_id = connection.execute(sa.select(roles.c.id).where(roles.c.name == "Nurse")).scalar_one_or_none()
    appointment_read_id = connection.execute(sa.select(permissions.c.id).where(permissions.c.key == "appointments:read")).scalar_one_or_none()
    if nurse_id is not None and appointment_read_id is not None:
        existing = connection.execute(sa.select(role_permissions.c.role_id).where(role_permissions.c.role_id == nurse_id, role_permissions.c.permission_id == appointment_read_id)).first()
        if existing is None:
            connection.execute(role_permissions.insert().values(role_id=nurse_id, permission_id=appointment_read_id))


def downgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    nurse_id = connection.execute(sa.select(roles.c.id).where(roles.c.name == "Nurse")).scalar_one_or_none()
    appointment_read_id = connection.execute(sa.select(permissions.c.id).where(permissions.c.key == "appointments:read")).scalar_one_or_none()
    if nurse_id is not None and appointment_read_id is not None:
        connection.execute(role_permissions.delete().where(role_permissions.c.role_id == nurse_id, role_permissions.c.permission_id == appointment_read_id))
    op.drop_index("uq_consultations_appointment_id", table_name="consultations")
    op.drop_index("uq_vital_signs_appointment_id", table_name="vital_signs")
    op.drop_index("ix_vital_signs_appointment_id", table_name="vital_signs")
    op.drop_constraint("fk_vital_signs_appointment_id", "vital_signs", type_="foreignkey")
    op.drop_column("vital_signs", "appointment_id")
    op.drop_column("appointments", "reschedule_reason")
