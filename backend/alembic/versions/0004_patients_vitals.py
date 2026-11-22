"""Create patients and vital-sign records.

Revision ID: 0004_patients_vitals
Revises: 0003_staff
Create Date: 2026-11-22
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_patients_vitals"
down_revision: Union[str, None] = "0003_staff"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("identity_type", sa.String(length=40), nullable=False),
        sa.Column("identity_number", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("sex", sa.String(length=30), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("origin", sa.String(length=160), nullable=False),
        sa.Column("maternal_language", sa.String(length=100), nullable=False),
        sa.Column("background", sa.String(length=2000), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("identity_type", "identity_number", name="uq_patient_identity"),
    )
    op.create_index("ix_patients_identity_number", "patients", ["identity_number"], unique=False)
    op.create_index("ix_patients_status", "patients", ["status"], unique=False)

    op.create_table(
        "vital_signs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("heart_rate_bpm", sa.Integer(), nullable=False),
        sa.Column("respiratory_rate", sa.Integer(), nullable=False),
        sa.Column("systolic_bp", sa.Integer(), nullable=False),
        sa.Column("diastolic_bp", sa.Integer(), nullable=False),
        sa.Column("oxygen_saturation", sa.Float(), nullable=False),
        sa.Column("notes", sa.String(length=1000), nullable=True),
    )
    op.create_index("ix_vital_signs_patient_id", "vital_signs", ["patient_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_vital_signs_patient_id", table_name="vital_signs")
    op.drop_table("vital_signs")
    op.drop_index("ix_patients_status", table_name="patients")
    op.drop_index("ix_patients_identity_number", table_name="patients")
    op.drop_table("patients")
