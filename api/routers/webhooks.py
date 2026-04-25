from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from datetime import datetime

from api.dependencies import verify_api_key, get_db
from core.services.appointment_service import (
    get_appointment_by_booking_id,
    confirm_appointment,
    cancel_appointment,
)
from core.services.user_service import get_user_by_id
from core.services.notification_service import notify_user
from core.models.appointment import AppointmentStatus

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class BookingStatusUpdate(BaseModel):
    booking_id: str
    status: str
    ticket_number: str | None = None
    updated_at: datetime | None = None


@router.post("/booking-status")
async def booking_status_webhook(
    payload: BookingStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    appointment = await get_appointment_by_booking_id(db, payload.booking_id)

    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if payload.status == "confirmed" and payload.ticket_number:
        await confirm_appointment(
            db,
            appointment,
            ticket_number=payload.ticket_number,
            queue_booking_id=payload.booking_id,
        )

    elif payload.status in ("cancelled", "missed", "completed"):
        status_map = {
            "cancelled": AppointmentStatus.CANCELLED,
            "missed": AppointmentStatus.MISSED,
            "completed": AppointmentStatus.COMPLETED,
        }
        appointment.status = status_map[payload.status]
        db.add(appointment)
        await db.flush()
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported status: {payload.status}",
        )

    user = await get_user_by_id(db, appointment.user_id)
    if user:
        await notify_user(appointment, user)

    return {"ok": True}