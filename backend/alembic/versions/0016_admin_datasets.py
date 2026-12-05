"""Persist Administrator-imported simulated datasets and examples.

Revision ID: 0016_admin_datasets
Revises: 0015_standalone_translator
"""
from alembic import op
import sqlalchemy as sa

revision = "0016_admin_datasets"
down_revision = "0015_standalone_translator"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "datasets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("language", sa.String(length=2), nullable=False),
        sa.Column("phrase_count", sa.Integer(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "dataset_examples",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("spanish_text", sa.Text(), nullable=False),
        sa.Column("audio_path", sa.String(length=1000), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_dataset_examples_dataset_id", "dataset_examples", ["dataset_id"])


def downgrade() -> None:
    op.drop_index("ix_dataset_examples_dataset_id", table_name="dataset_examples")
    op.drop_table("dataset_examples")
    op.drop_table("datasets")
