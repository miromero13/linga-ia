"""Create staff profiles.

Revision ID: 0003_staff
Revises: 0002_seed_rbac
Create Date: 2026-11-22
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_staff"
down_revision: Union[str, None] = "0002_seed_rbac"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "staff",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("position", sa.String(length=120), nullable=False),
        sa.Column("specialty", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", name="uq_staff_user_id"),
    )
    op.create_index("ix_staff_user_id", "staff", ["user_id"], unique=False)
    op.create_index("ix_staff_full_name", "staff", ["full_name"], unique=False)
    op.create_index("ix_staff_status", "staff", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_staff_status", table_name="staff")
    op.drop_index("ix_staff_full_name", table_name="staff")
    op.drop_index("ix_staff_user_id", table_name="staff")
    op.drop_table("staff")
