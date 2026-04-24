"""
Клієнт до API системи електронної черги АСТОР.
Base URL: https://echerg.cherkasyoblenergo.com/echerg
"""
import logging
from datetime import date
from dataclasses import dataclass

import httpx

from core.config import settings

logger = logging.getLogger(__name__)

COK_ID = 1  # ID Центрального ЦОК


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

    async def _get_session(self) -> dict:
        """
        Ініціалізація сесії через термінальний ключ.
        Повертає cookies для подальших запитів.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/getIsActualTerminalKey",
                params={"key": self.terminal_key},
            )
            resp.raise_for_status()
            # Зберігаємо session cookie
            self._session_cookie = resp.cookies.get("IDHTTPSESSIONID")
            return dict(resp.cookies)

    def _get_headers(self) -> dict:
        headers = {
            "token": "",
            "Accept": "*/*",
        }
        if self._session_cookie:
            headers["Cookie"] = f"IDHTTPSESSIONID={self._session_cookie}"
        return headers

    async def _ensure_session(self):
        """Отримати сесію якщо ще немає."""
        if not self._session_cookie:
            await self._get_session()

    async def get_service_groups(self) -> list[ServiceGroup]:
        """Отримати список груп послуг."""
        await self._ensure_session()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/getListPosiGroup",
                headers=self._get_headers(),
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("Result") != 1:
            logger.error(f"getListPosiGroup error: {data.get('ErrorText')}")
            return []

        return [
            ServiceGroup(
                id=str(item["ID"]),
                name=item["Name"],
            )
            for item in data.get("DataArray", [])
        ]

    async def get_available_slots(
        self,
        group_id: str,
        date_from: date,
        date_to: date,
    ) -> list[TimeSlot]:
        """Отримати доступні слоти."""
        await self._ensure_session()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/getAllowedDay",
                params={
                    "ID_COK": self.cok_id,
                    "ID_GROUP": group_id,
                },
                headers=self._get_headers(),
            )
            resp.raise_for_status()
            days_data = resp.json()

        if days_data.get("Result") != 1:
            logger.error(f"getAllowedDay error: {days_data.get('ErrorText')}")
            return []

        allowed_days = [
            item["DateCherg"]
            for item in days_data.get("DataArray", [])
        ]

        if not allowed_days:
            return []

        slots = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for day_str in allowed_days:
                try:
                    resp = await client.get(
                        f"{self.base_url}/getListEmptyTime",
                        params={
                            "ID_COK": self.cok_id,
                            "ID_GROUP": group_id,
                            "DATE": day_str,
                        },
                        headers=self._get_headers(),
                    )
                    resp.raise_for_status()
                    time_data = resp.json()

                    if time_data.get("Result") != 1:
                        continue

                    times = [
                        item["TimeVisit"]
                        for item in time_data.get("DataArray", [])
                    ]

                    if times:
                        day, month, year = day_str.split(".")
                        slot_date = date(int(year), int(month), int(day))
                        slots.append(TimeSlot(date=slot_date, times=times))

                except Exception as e:
                    logger.error(f"getListEmptyTime error for {day_str}: {e}")
                    continue

        return slots

    async def create_booking(
        self,
        phone: str,
        group_id: str,
        booking_date: date,
        booking_time: str,
        group_name: str = "",
    ) -> BookingResult:
        """Створити бронювання."""
        await self._ensure_session()

        date_str = booking_date.strftime("%d.%m.%Y")

        payload = {
            "COK": {
                "ID": self.cok_id,
                "Name": "Центральний",
                "Adress": "м.Черкаси",
                "Phone": "-",
                "IsVisible": 1,
            },
            "DateVisit": {
                "DateCherg": date_str,
                "DayName": "",
            },
            "PoslGroup": {
                "ID": int(group_id),
                "Name": group_name,
                "Truv": 0,
            },
            "TimeCherg": {
                "DateVisit": date_str,
                "TimeVisit": booking_time,
            },
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/setReservedTime",
                json=payload,
                headers=self._get_headers(),
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("Result") != 1:
            error = data.get("ErrorText", "Unknown error")
            logger.error(f"setReservedTime error: {error}")
            # Скидаємо сесію — можливо протухла
            self._session_cookie = None
            raise Exception(f"Booking failed: {error}")

        ticket_number = str(data.get("Value", ""))
        booking_id = f"{date_str}_{group_id}_{booking_time}_{phone[-4:]}"

        return BookingResult(
            booking_id=booking_id,
            ticket_number=ticket_number,
            status="confirmed",
        )

    async def cancel_booking(self, booking_id: str) -> bool:
        """Скасування — не реалізовано в API."""
        logger.warning(f"Cancel not supported: {booking_id}")
        return True


# Singleton
queue_client = QueueApiClient()