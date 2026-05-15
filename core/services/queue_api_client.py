import asyncio
import logging
from datetime import date
from dataclasses import dataclass

import httpx

from core.config import settings

logger = logging.getLogger(__name__)

COK_ID = 1


class QueueApiError(Exception):
    pass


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
        self._session_cookie = None
        self._session_lock = asyncio.Lock()

    async def _get_session(self) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
            resp = await client.get(
                f"{self.base_url}/getIsActualTerminalKey",
                params={"key": self.terminal_key},
                headers={"Host": settings.queue_api_host} if settings.queue_api_host else {},
            )
            resp.raise_for_status()
            self._session_cookie = resp.cookies.get("IDHTTPSESSIONID")
            return dict(resp.cookies)

    def _get_headers(self) -> dict:
        headers = {
            "token": "",
            "Accept": "application/json, text/plain, */*",
        }
        if settings.queue_api_host:
            headers["Host"] = settings.queue_api_host
        if self._session_cookie:
            headers["Cookie"] = f"IDHTTPSESSIONID={self._session_cookie}"
        return headers

    async def _ensure_session(self):
        if self._session_cookie:
            return
        async with self._session_lock:
            if not self._session_cookie:
                await self._get_session()

    def _invalidate_session(self):
        self._session_cookie = None

    async def get_service_groups(self) -> list[ServiceGroup]:
        await self._ensure_session()
        try:
            async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
                resp = await client.get(
                    f"{self.base_url}/getListPoslGroup",
                    headers=self._get_headers(),
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as e:
            raise QueueApiError(f"getListPoslGroup error: {e}") from e

        if data.get("Result") != 1:
            self._invalidate_session()
            return []

        return [
            ServiceGroup(id=str(item["ID"]), name=item["Name"])
            for item in data.get("DataArray", [])
        ]

    async def get_available_slots(self, group_id: str, date_from: date, date_to: date) -> list[TimeSlot]:
        await self._ensure_session()
        try:
            async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
                resp = await client.get(
                    f"{self.base_url}/getAllowedDay",
                    params={"ID_COK": self.cok_id, "ID_GROUP": group_id},
                    headers=self._get_headers(),
                )
                resp.raise_for_status()
                days_data = resp.json()
        except httpx.HTTPError as e:
            raise QueueApiError(f"getAllowedDay error: {e}") from e

        if days_data.get("Result") != 1:
            self._invalidate_session()
            return []

        allowed_days = [item["DateCherg"] for item in days_data.get("DataArray", [])]
        if not allowed_days:
            return []

        async def fetch_day(client: httpx.AsyncClient, day_str: str):
            try:
                resp = await client.get(
                    f"{self.base_url}/getListEmptyTime",
                    params={"ID_COK": self.cok_id, "ID_GROUP": group_id, "DATE": day_str},
                    headers=self._get_headers(),
                )
                resp.raise_for_status()
                time_data = resp.json()
                if time_data.get("Result") != 1:
                    return None
                times = [item["TimeVisit"] for item in time_data.get("DataArray", [])]
                if not times:
                    return None
                day, month, year = day_str.split(".")
                return TimeSlot(date=date(int(year), int(month), int(day)), times=times)
            except Exception as e:
                logger.error(f"getListEmptyTime error for {day_str}: {e}")
                return None

        async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
            results = await asyncio.gather(*[fetch_day(client, day) for day in allowed_days])

        return [slot for slot in results if slot is not None]

    async def create_booking(self, phone: str, group_id: str, booking_date: date, booking_time: str, group_name: str = "") -> BookingResult:
        await self._ensure_session()
        date_str = booking_date.strftime("%d.%m.%Y")
        payload = {
            "COK": {"ID": self.cok_id, "Name": settings.queue_cok_name, "Adress": settings.queue_cok_address, "Phone": "-", "IsVisible": 1},
            "DateVisit": {"DateCherg": date_str, "DayName": ""},
            "PoslGroup": {"ID": int(group_id), "Name": group_name, "Truv": 0},
            "TimeCherg": {"DateVisit": date_str, "TimeVisit": booking_time},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, verify=False) as client:
                resp = await client.post(
                    f"{self.base_url}/setRezervedTime",
                    params={"key": self.terminal_key},
                    json=payload,
                    headers=self._get_headers(),
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as e:
            self._invalidate_session()
            raise QueueApiError(f"setRezervedTime error: {e}") from e

        if data.get("Result") != 1:
            self._invalidate_session()
            raise QueueApiError(f"Booking failed: {data.get('ErrorText')}")

        ticket_number = str(data.get("Value") or data.get("DataObject", {}).get("Nomer", ""))
        booking_id = f"{date_str}_{group_id}_{booking_time}_{phone[-4:]}"
        return BookingResult(booking_id=booking_id, ticket_number=ticket_number, status="confirmed")

    async def cancel_booking(self, booking_id: str) -> bool:
        raise NotImplementedError("Скасування не підтримується API АСТОР")


queue_client = QueueApiClient()
