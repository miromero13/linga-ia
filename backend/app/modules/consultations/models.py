"""Persisted clinical consultation records."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...db.base import Base
from ..appointments.models import Appointment
from ..patients.models import Patient
from ..staff.models import Staff


class Consultation(Base):
    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointments.id"), nullable=True, index=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), nullable=False, index=True)
    diagnosis: Mapped[str] = mapped_column(String(4000), nullable=False)
    prescription: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    evolution: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    appointment: Mapped[Appointment | None] = relationship(back_populates="consultation")
    patient: Mapped[Patient] = relationship()
    staff: Mapped[Staff] = relationship()
