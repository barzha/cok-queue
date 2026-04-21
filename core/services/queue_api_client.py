"""
Клієнт до зовнішнього API системи черги.
Поки працює як заглушка — повертає тестові дані.
Коли розробники черги нададуть реальний API — замінити тіло методів.
"""
from datetime import date, timedelta
from dataclasses import dataclass

from core.config import settings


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
        self.api_key = settings.queue_api_key
        self.timeout = settings.queue_api_timeout

    async def get_service_groups(self) -> list[ServiceGroup]:
        """Отримати список груп послуг."""
        # TODO: замінити на реальний HTTP запит
        # async with httpx.AsyncClient() as client:
        #     response = await client.get(
        #         f"{self.base_url}/service-groups",
        #         headers={"X-API-Key": self.api_key},
        #         timeout=self.timeout,
        #     )
        #     data = response.json()
        #     return [ServiceGroup(**g) for g in data["groups"]]

        return [
            ServiceGroup(id="1", name="Укладання договору"),
            ServiceGroup(id="2", name="Технічне підключення"),
            ServiceGroup(id="3", name="Розрахунки та оплата"),
            ServiceGroup(id="4", name="Прийом показів лічильника"),
            ServiceGroup(id="5", name="Інше"),
        ]

    async def get_available_slots(
        self,
        group_id: str,
        date_from: date,
        date_to: date,
    ) -> list[TimeSlot]:
        """Отримати доступні слоти для запису."""
        # TODO: замінити на реальний HTTP запит

        slots = []
        current = date_from
        while current <= date_to:
            if current.weekday() < 5:  # Пн-Пт
                slots.append(TimeSlot(
                    date=current,
                    times=["09:00", "09:30", "10:00", "10:30",
                           "11:00", "11:30", "13:00", "13:30",
                           "14:00", "14:30", "15:00", "15:30"],
                ))
            current += timedelta(days=1)
        return slots

    async def create_booking(
        self,
        phone: str,
        group_id: str,
        booking_date: date,
        booking_time: str,
    ) -> BookingResult:
        """Створити бронювання в системі черги."""
        # TODO: замінити на реальний HTTP запит

        import random
        import string
        ticket = "".join(random.choices(string.ascii_uppercase, k=1)) + \
                 str(random.randint(100, 999))
        booking_id = "BK" + "".join(random.choices(string.digits, k=8))

        return BookingResult(
            booking_id=booking_id,
            ticket_number=ticket,
            status="confirmed",
        )

    async def cancel_booking(self, booking_id: str) -> bool:
        """Скасувати бронювання в системі черги."""
        # TODO: замінити на реальний HTTP запит
        return True


# Singleton
queue_client = QueueApiClient()