"""Add metadata-only clinical translator authorization and calls.

Revision ID: 0014_clinical_translator
Revises: 0013_retire_translation_perm
"""
from alembic import op
import sqlalchemy as sa

revision = "0014_clinical_translator"
down_revision = "0013_retire_translation_perm"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "translator_contexts",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("appointment_id", sa.Integer(), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow", sa.String(20), nullable=False),
        sa.Column("patient_language", sa.String(8), nullable=False),
        sa.Column("owner_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_translator_contexts_actor_status", "translator_contexts", ["actor_id", "status"])
    op.create_table(
        "translator_calls",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("provider_call_id", sa.String(128), nullable=True, unique=True),
        sa.Column("context_id", sa.String(32), sa.ForeignKey("translator_contexts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_confirmed", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_translator_calls_status_activity", "translator_calls", ["status", "last_activity_at"])
    op.create_index("ix_translator_calls_actor_id", "translator_calls", ["actor_id"])
    op.create_index(
        "uq_translator_calls_one_outstanding_per_actor",
        "translator_calls",
        ["actor_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('creating', 'active', 'unconfirmed')"),
        postgresql_where=sa.text("status IN ('creating', 'active', 'unconfirmed')"),
    )


def downgrade() -> None:
    op.drop_index("uq_translator_calls_one_outstanding_per_actor", table_name="translator_calls")
    op.drop_index("ix_translator_calls_status_activity", table_name="translator_calls")
    op.drop_table("translator_calls")
    op.drop_index("ix_translator_contexts_actor_status", table_name="translator_contexts")
    op.drop_table("translator_contexts")
