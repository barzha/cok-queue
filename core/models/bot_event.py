from datetime import datetime
from sqlalchemy import BigInteger, String, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from core.database import Base


class BotEvent(Base):
    __tablename__ = "bot_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    platform: Mapped[str] = mapped_column(String(20))  # telegram / viber
    event_type: Mapped[str] = mapped_column(String(50))  # start, menu_open, service_select, date_select, time_select, confirm, cancel, error, my_appointments
    event_data: Mapped[str | None] = mapped_column(String(500), nullable=True)  # JSON деталі
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())