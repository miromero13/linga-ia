"""Assign nurses to appointments for the vital-sign workflow.

Revision ID: 0012_nurse_appointment_workflow
Revises: 0011_physician_scope
Create Date: 2026-11-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_nurse_workflow"
down_revision: Union[str, None] = "0011_physician_scope"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("appointments", sa.Column("nurse_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_appointments_nurse_id", "appointments", "staff", ["nurse_id"], ["id"])
    op.create_index("ix_appointments_nurse_id", "appointments", ["nurse_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_appointments_nurse_id", table_name="appointments")
    op.drop_constraint("fk_appointments_nurse_id", "appointments", type_="foreignkey")
    op.drop_column("appointments", "nurse_id")
