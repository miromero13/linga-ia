"""Appointment scheduling persistence model."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ...db.base import Base
from ..patients.models import Patient  # noqa: F401 — ensure related table is registered
from ..staff.models import Staff  # noqa: F401 — ensure related table is registered


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index(
            "uq_appointments_active_physician_time",
            "physician_id",
            "starts_at",
            unique=True,
            sqlite_where=text("status != 'cancelled'"),
            postgresql_where=text("status != 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    physician_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), nullable=False, index=True)
    nurse_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"), nullable=True, index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled", index=True)
    reschedule_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    patient: Mapped["Patient"] = relationship()
    physician: Mapped["Staff"] = relationship(foreign_keys=[physician_id])
    nurse: Mapped["Staff | None"] = relationship(foreign_keys=[nurse_id])
    consultation: Mapped["Consultation | None"] = relationship(back_populates="appointment", uselist=False)
    vital_sign: Mapped["VitalSign | None"] = relationship(back_populates="appointment", uselist=False)

    @property
    def consultation_id(self) -> int | None:
        return self.consultation.id if self.consultation is not None else None

    @property
    def vital_sign_id(self) -> int | None:
        return self.vital_sign.id if self.vital_sign is not None else None

    @property
    def patient_name(self) -> str:
        return f"{self.patient.first_name} {self.patient.last_name}"

    @property
    def physician_name(self) -> str:
        return self.physician.full_name

    @property
    def nurse_name(self) -> str | None:
        return self.nurse.full_name if self.nurse is not None else None
