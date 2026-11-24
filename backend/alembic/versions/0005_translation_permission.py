"""Add the translation permission to the RBAC catalog.

Revision ID: 0005_translation_permission
Revises: 0004_patients_vitals
Create Date: 2026-11-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_translation_permission"
down_revision: Union[str, None] = "0004_patients_vitals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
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

    permission = connection.execute(
        sa.select(permissions.c.id).where(permissions.c.key == "translations:use")
    ).first()
    if permission is None:
        connection.execute(
            permissions.insert().values(
                key="translations:use",
                description="Use speech recognition and translation",
            )
        )
        permission = connection.execute(
            sa.select(permissions.c.id).where(permissions.c.key == "translations:use")
        ).first()

    physician = connection.execute(
        sa.select(roles.c.id).where(roles.c.name == "Physician")
    ).first()
    if permission is not None and physician is not None:
        association = connection.execute(
            sa.select(role_permissions.c.role_id).where(
                role_permissions.c.role_id == physician.id,
                role_permissions.c.permission_id == permission.id,
            )
        ).first()
        if association is None:
            connection.execute(
                role_permissions.insert().values(
                    role_id=physician.id,
                    permission_id=permission.id,
                )
            )


def downgrade() -> None:
    connection = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", sa.Integer),
        sa.column("key", sa.String),
    )
    role_permissions = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Integer),
        sa.column("permission_id", sa.Integer),
    )
    permission = connection.execute(
        sa.select(permissions.c.id).where(permissions.c.key == "translations:use")
    ).first()
    if permission is not None:
        connection.execute(
            role_permissions.delete().where(role_permissions.c.permission_id == permission.id)
        )
        connection.execute(permissions.delete().where(permissions.c.id == permission.id))
