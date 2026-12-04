"""Retire the permission belonging to the removed local translator.

Revision ID: 0013_retire_translation_perm
Revises: 0012_nurse_workflow

Only the obsolete permission and its role associations are removed. Historical
migrations remain unchanged. Preserve a restricted backup of those rows before
applying this data retirement; restoring authorization requires an explicit
operator decision, not an automatic downgrade that grants permissions.
"""

from alembic import op


revision = "0013_retire_translation_perm"
down_revision = "0012_nurse_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN "
        "(SELECT id FROM permissions WHERE key = 'translations:use')"
    )
    op.execute("DELETE FROM permissions WHERE key = 'translations:use'")


def downgrade() -> None:
    raise RuntimeError(
        "Restoring the retired translation permission is a security operation. "
        "Restore only its permission and role-link rows from the verified "
        "pre-migration RBAC backup before explicitly restoring the previous "
        "migration revision. Do not restore clinical tables or grant default roles."
    )
