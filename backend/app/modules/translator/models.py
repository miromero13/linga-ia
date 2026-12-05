"""Authorization and provider-call metadata; never store media or clinical text."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from ...db.base import Base


class TranslatorContext(Base):
    __tablename__ = "translator_contexts"
    __table_args__ = (Index("ix_translator_contexts_actor_status", "actor_id", "status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), nullable=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointments.id", ondelete="CASCADE"), nullable=True)
    workflow: Mapped[str] = mapped_column(String(20), nullable=False)
    patient_language: Mapped[str] = mapped_column(String(8), nullable=False)
    owner_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class TranslatorCall(Base):
    __tablename__ = "translator_calls"
    __table_args__ = (
        Index("ix_translator_calls_status_activity", "status", "last_activity_at"),
        Index(
            "uq_translator_calls_one_outstanding_per_actor",
            "actor_id",
            unique=True,
            sqlite_where=text("status IN ('creating', 'active', 'unconfirmed')"),
            postgresql_where=text("status IN ('creating', 'active', 'unconfirmed')"),
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    provider_call_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    context_id: Mapped[str] = mapped_column(ForeignKey("translator_contexts.id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    close_confirmed: Mapped[bool] = mapped_column(default=False, nullable=False)
