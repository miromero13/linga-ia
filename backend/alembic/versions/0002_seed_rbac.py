"""Seed stable Sprint 1 roles and permissions.

Revision ID: 0002_seed_rbac
Revises: 0001_identity_auth
Create Date: 2026-11-22
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_seed_rbac"
down_revision: Union[str, None] = "0001_identity_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERMISSIONS = {
    "users:read": "Read users and role assignments",
    "users:write": "Create and edit users and role assignments",
    "users:deactivate": "Deactivate user accounts",
    "roles:read": "Read roles and permissions",
    "roles:write": "Manage role permissions",
    "staff:read": "Read staff profiles",
    "staff:write": "Create and edit staff profiles",
    "patients:read": "Read patient records",
    "patients:write": "Create and edit patient records",
    "vitals:read": "Read patient vital signs",
    "vitals:write": "Record patient vital signs",
    "audit:read": "Read audit events",
    "translations:use": "Use speech recognition and translation",
    "consultations:read": "Read clinical consultations",
    "consultations:write": "Create and edit clinical consultations",
    "appointments:read": "Read appointments",
    "appointments:write": "Schedule and manage appointments",
    "reports:read": "Read operational reports",
}

ROLE_PERMISSIONS = {
    "Administrator": tuple(PERMISSIONS),
    "Physician": (
        "patients:read",
        "vitals:read",
        "staff:read",
        "translations:use",
        "consultations:read",
        "consultations:write",
        "appointments:read",
    ),
    "Nurse": ("patients:read", "vitals:read", "vitals:write", "staff:read"),
    "Administrative staff": (
        "patients:read",
        "patients:write",
        "staff:read",
        "appointments:read",
        "appointments:write",
    ),
    "Patient": ("patients:read", "vitals:read"),
}


def upgrade() -> None:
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
        sa.column("description", sa.String),
    )
    role_permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )
    connection = op.get_bind()
    connection.execute(
        permissions.insert(),
        [{"key": key, "description": description} for key, description in PERMISSIONS.items()],
    )
    permission_ids = {
        row.key: row.id
        for row in connection.execute(sa.select(permissions.c.key, permissions.c.id)).fetchall()
    }
    connection.execute(
        roles.insert(),
        [{"name": name, "description": f"{name} role"} for name in ROLE_PERMISSIONS],
    )
    role_ids = {
        row.name: row.id
        for row in connection.execute(sa.select(roles.c.name, roles.c.id)).fetchall()
    }
    connection.execute(
        role_permissions.insert(),
        [
            {"role_id": role_ids[role_name], "permission_id": permission_ids[permission_key]}
            for role_name, permission_keys in ROLE_PERMISSIONS.items()
            for permission_key in permission_keys
        ],
    )


def downgrade() -> None:
    connection = op.get_bind()
    role_table = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    permission_table = sa.table("permissions", sa.column("id", sa.Integer), sa.column("key", sa.String))
    role_permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )
    role_ids = [
        row.id
        for row in connection.execute(
            sa.select(role_table.c.id).where(role_table.c.name.in_(ROLE_PERMISSIONS))
        )
    ]
    permission_ids = [
        row.id
        for row in connection.execute(
            sa.select(permission_table.c.id).where(permission_table.c.key.in_(PERMISSIONS))
        )
    ]
    connection.execute(role_permissions.delete().where(role_permissions.c.role_id.in_(role_ids)))
    connection.execute(role_table.delete().where(role_table.c.id.in_(role_ids)))
    connection.execute(permission_table.delete().where(permission_table.c.id.in_(permission_ids)))
