from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from datetime import date, time, datetime

from api.dependencies import verify_api_key, get_db
from core.services.appointment_service import get_appointment_by_booking_id

router = APIRouter(prefix="/appointments", tags=["appointments"])


class AppointmentResponse(BaseModel):
    booking_id: str
    phone: str
    group_id: str
    group_name: str
    date: date
    time: time
    status: str
    ticket_number: str | None
    platform: str
    created_at: datetime


@router.get("/{booking_id}", response_model=AppointmentResponse)
async def get_appointment(
    booking_id: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    appointment = await get_appointment_by_booking_id(db, booking_id)

    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    return AppointmentResponse(
        booking_id=appointment.queue_booking_id,
        phone=appointment.phone,
        group_id=appointment.service_group_id,
        group_name=appointment.service_group_name,
        date=appointment.appointment_date,
        time=appointment.appointment_time,
        status=appointment.status.value,
        ticket_number=appointment.ticket_number,
        platform=appointment.platform.value,
        created_at=appointment.created_at,
    )