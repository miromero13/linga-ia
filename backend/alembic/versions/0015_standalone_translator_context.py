"""Allow standalone administrative translator contexts.

Revision ID: 0015_standalone_translator
Revises: 0014_clinical_translator
"""
from alembic import op

revision = "0015_standalone_translator"
down_revision = "0014_clinical_translator"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("translator_contexts", "patient_id", nullable=True)
    op.alter_column("translator_contexts", "appointment_id", nullable=True)


def downgrade() -> None:
    op.alter_column("translator_contexts", "appointment_id", nullable=False)
    op.alter_column("translator_contexts", "patient_id", nullable=False)
