"""
core/models/user.py — модель користувача
 
Один запис = одна людина, яка взаємодіє з ботом.
Один користувач може мати обліковий запис і в Telegram, і у Viber
(зв'язок через номер телефону).
"""
from datetime import datetime
from sqlalchemy import BigInteger, String, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
 
from core.database import Base
 
 
class User(Base):
    __tablename__ = "users"
 
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
 
    # ── Telegram ──────────────────────────────────────────────────────────────
    telegram_id: Mapped[int | None] = mapped_column(
        BigInteger, unique=True, nullable=True, index=True,
        comment="Telegram user_id (chat_id)"
    )
    telegram_username: Mapped[str | None] = mapped_column(String(64), nullable=True)
 
    # ── Viber ─────────────────────────────────────────────────────────────────
    viber_id: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True,
        comment="Viber user ID"
    )
    viber_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
 
    # ── Спільні дані ──────────────────────────────────────────────────────────
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, index=True,
        comment="Нормалізований номер: +380XXXXXXXXX"
    )
    full_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
 
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
 
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
 
    # ── Зв'язки ───────────────────────────────────────────────────────────────
    appointments: Mapped[list["Appointment"]] = relationship(  # noqa: F821
        back_populates="user", cascade="all, delete-orphan"
    )
 
    def __repr__(self) -> str:
        return f"<User id={self.id} phone={self.phone}>"