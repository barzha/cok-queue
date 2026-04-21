import enum
from datetime import datetime, date, time
from sqlalchemy import (
    BigInteger, String, Date, Time, DateTime,
    ForeignKey, Enum as SAEnum, func, UniqueConstraint, Text
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class AppointmentStatus(str, enum.Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    MISSED    = "missed"
    COMPLETED = "completed"


class Platform(str, enum.Enum):
    TELEGRAM = "telegram"
    VIBER    = "viber"


class Appointment(Base):
    __tablename__ = "appointments"

    __table_args__ = (
        UniqueConstraint("phone", "appointment_date", name="uq_phone_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    service_group_id: Mapped[str] = mapped_column(String(64), nullable=False)
    service_group_name: Mapped[str] = mapped_column(String(256), nullable=False)
    appointment_date: Mapped[date] = mapped_column(Date, nullable=False)
    appointment_time: Mapped[time] = mapped_column(Time, nullable=False)
    ticket_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    queue_booking_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)

    status: Mapped[AppointmentStatus] = mapped_column(
        SAEnum(AppointmentStatus, name="appointment_status", values_callable=lambda x: [e.value for e in x]),
        default=AppointmentStatus.PENDING,
        nullable=False,
        index=True,
    )
    platform: Mapped[Platform] = mapped_column(
        SAEnum(Platform, name="platform", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )

    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="appointments")

    def __repr__(self) -> str:
        return f"<Appointment id={self.id} phone={self.phone}>"