"""Add consultations, appointments and operational permissions.

Revision ID: 0006_clinical_operations
Revises: 0005_translation_permission
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_clinical_operations"
down_revision: Union[str, None] = "0005_translation_permission"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_PERMISSIONS = {
    "consultations:read": "Read clinical consultations",
    "consultations:write": "Create and edit clinical consultations",
    "appointments:read": "Read appointments",
    "appointments:write": "Schedule and manage appointments",
    "reports:read": "Read operational reports",
}

ROLE_PERMISSION_KEYS = {
    "Administrator": tuple(NEW_PERMISSIONS),
    "Physician": ("consultations:read", "consultations:write", "appointments:read"),
    "Administrative staff": ("appointments:read", "appointments:write"),
}


def upgrade() -> None:
    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("physician_id", sa.Integer(), sa.ForeignKey("staff.id"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="scheduled"),
    )
    op.create_index("ix_appointments_patient_id", "appointments", ["patient_id"])
    op.create_index("ix_appointments_physician_id", "appointments", ["physician_id"])
    op.create_index("ix_appointments_status", "appointments", ["status"])
    op.create_index(
        "uq_appointments_active_physician_time",
        "appointments",
        ["physician_id", "starts_at"],
        unique=True,
        postgresql_where=sa.text("status != 'cancelled'"),
    )

    op.create_table(
        "consultations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("appointment_id", sa.Integer(), sa.ForeignKey("appointments.id"), nullable=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("staff_id", sa.Integer(), sa.ForeignKey("staff.id"), nullable=False),
        sa.Column("diagnosis", sa.String(length=4000), nullable=False),
        sa.Column("prescription", sa.String(length=4000), nullable=True),
        sa.Column("evolution", sa.String(length=4000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_consultations_appointment_id", "consultations", ["appointment_id"])
    op.create_index("ix_consultations_patient_id", "consultations", ["patient_id"])
    op.create_index("ix_consultations_staff_id", "consultations", ["staff_id"])

    connection = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", sa.Integer),
        sa.column("key", sa.String),
        sa.column("description", sa.String),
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

    permission_ids: dict[str, int] = {}
    for key, description in NEW_PERMISSIONS.items():
        permission = connection.execute(
            sa.select(permissions.c.id).where(permissions.c.key == key)
        ).first()
        if permission is None:
            connection.execute(permissions.insert().values(key=key, description=description))
            permission = connection.execute(
                sa.select(permissions.c.id).where(permissions.c.key == key)
            ).first()
        permission_ids[key] = permission.id

    role_ids = {
        row.name: row.id
        for row in connection.execute(
            sa.select(roles.c.name, roles.c.id).where(roles.c.name.in_(ROLE_PERMISSION_KEYS))
        )
    }
    for role_name, permission_keys in ROLE_PERMISSION_KEYS.items():
        role_id = role_ids.get(role_name)
        if role_id is None:
            continue
        for key in permission_keys:
            association = connection.execute(
                sa.select(role_permissions.c.role_id).where(
                    role_permissions.c.role_id == role_id,
                    role_permissions.c.permission_id == permission_ids[key],
                )
            ).first()
            if association is None:
                connection.execute(
                    role_permissions.insert().values(
                        role_id=role_id,
                        permission_id=permission_ids[key],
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
    permission_rows = connection.execute(
        sa.select(permissions.c.id).where(permissions.c.key.in_(NEW_PERMISSIONS))
    ).fetchall()
    permission_ids = [row.id for row in permission_rows]
    if permission_ids:
        connection.execute(
            role_permissions.delete().where(role_permissions.c.permission_id.in_(permission_ids))
        )
        connection.execute(permissions.delete().where(permissions.c.id.in_(permission_ids)))

    op.drop_index("ix_consultations_staff_id", table_name="consultations")
    op.drop_index("ix_consultations_patient_id", table_name="consultations")
    op.drop_index("ix_consultations_appointment_id", table_name="consultations")
    op.drop_table("consultations")
    op.drop_index("uq_appointments_active_physician_time", table_name="appointments")
    op.drop_index("ix_appointments_status", table_name="appointments")
    op.drop_index("ix_appointments_physician_id", table_name="appointments")
    op.drop_index("ix_appointments_patient_id", table_name="appointments")
    op.drop_table("appointments")
