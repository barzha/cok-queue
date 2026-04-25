"""
Клієнт до API системи електронної черги АСТОР.
Base URL: https://echerg.cherkasyoblenergo.com/echerg
"""
import asyncio
import logging
from datetime import date
from dataclasses import dataclass

import httpx

from core.config import settings

logger = logging.getLogger(__name__)

COK_ID = 1  # ID Центрального ЦОК


class QueueApiError(Exception):
    """Помилка взаємодії з API АСТОР (включно з логічними відмовами)."""


@dataclass
class ServiceGroup:
    id: str
    name: str


@dataclass
class TimeSlot:
    date: date
    times: list[str]


@dataclass
class BookingResult:
    booking_id: str
    ticket_number: str
    status: str


class QueueApiClient:

    def __init__(self):
        self.base_url = settings.queue_api_base_url
        self.terminal_key = settings.queue_terminal_key
        self.cok_id = COK_ID
        self.timeout = 15
        self._session_cookie: str | None = None
        self._session_lock = asyncio.Lock()

    async def _get_session(self) -> dict:
    """Заглушка — реальний API недоступний з внутрішньої мережі."""
    self._session_cookie = "stub_session"
    return {}

    def _get_headers(self) -> dict:
        headers = {
            "token": "",
            "Accept": "*/*",
        }
        if self._session_cookie:
            headers["Cookie"] = f"IDHTTPSESSIONID={self._session_cookie}"
        return headers

    async def _ensure_session(self):
        """Отримати сесію якщо ще немає. Захищено locks щоб не дублювати при паралельних запитах."""
        if self._session_cookie:
            return
        async with self._session_lock:
            if not self._session_cookie:  # double-check після lock
                await self._get_session()

    def _invalidate_session(self):
        """Скидає поточний cookie — наступний запит отримає новий."""
        self._session_cookie = None

    async def get_service_groups(self) -> list[ServiceGroup]:
    """Заглушка з реальними послугами ЦОК."""
    return [
        ServiceGroup(id="1", name="Приєднання до електричних мереж (побутові споживачі)"),
        ServiceGroup(id="4", name="Розробка/узгодження ПКД"),
        ServiceGroup(id="10", name="Послуги комерційного обліку (побутові споживачі)"),
        ServiceGroup(id="17", name="АСКОЕ"),
        ServiceGroup(id="18", name="Коригування показів лічильника"),
        ServiceGroup(id="22", name="Договірні відносини (юридичні споживачі)"),
        ServiceGroup(id="26", name="Приєднання до електричних мереж (юридичні споживачі)"),
        ServiceGroup(id="27", name="Послуги комерційного обліку (юридичні споживачі)"),
        ServiceGroup(id="28", name="Договірні відносини (побутові споживачі)"),
    ]

    async def get_available_slots(self, group_id: str, date_from: date, date_to: date) -> list[TimeSlot]:
    """Заглушка — повертає тестові слоти."""
    from datetime import timedelta
    slots = []
    current = date_from
    while current <= date_to:
        if current.weekday() < 5:
            slots.append(TimeSlot(
                date=current,
                times=["09:00", "09:30", "10:00", "10:30", "11:00", "11:30",
                       "13:00", "13:30", "14:00", "14:30", "15:00", "15:30"],
            ))
        current += timedelta(days=1)
    return slots

    async def create_booking(self, phone: str, group_id: str, booking_date: date, booking_time: str, group_name: str = "") -> BookingResult:
    """Заглушка — повертає тестовий талон."""
    import random, string
    ticket = "".join(random.choices(string.ascii_uppercase, k=1)) + str(random.randint(100, 999))
    booking_id = f"{booking_date.strftime('%d.%m.%Y')}_{group_id}_{booking_time}_{phone[-4:]}"
    return BookingResult(booking_id=booking_id, ticket_number=ticket, status="confirmed")

    async def cancel_booking(self, booking_id: str) -> bool:
        """
        Скасування — не реалізовано в API АСТОР.
        Викидаємо явну помилку, щоб викликачі не вважали скасування успішним.
        """
        logger.warning(f"Cancel requested but not supported by АСТОР API: {booking_id}")
        raise NotImplementedError(
            "Скасування бронювання через API АСТОР не підтримується. "
            "Користувачу слід звернутись до адміністратора ЦОК."
        )


# Singleton
queue_client = QueueApiClient()
