from datetime import date, time, datetime, timezone
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from core.models.appointment import Appointment, AppointmentStatus, Platform
from core.models.user import User


async def has_appointment_today(
    db: AsyncSession,
    phone: str,
    check_date: date,
) -> bool:
    from sqlalchemy import text
    result = await db.execute(
        text("""
            SELECT id FROM appointments
            WHERE phone = :phone
              AND appointment_date = :check_date
              AND status NOT IN ('cancelled', 'missed')
            LIMIT 1
        """),
        {"phone": phone, "check_date": check_date}
    )
    return result.fetchone() is not None


async def create_appointment(
    db: AsyncSession,
    user: User,
    phone: str,
    service_group_id: str,
    service_group_name: str,
    appointment_date: date,
    appointment_time: time,
    platform: Platform,
) -> Appointment:
    """Створює новий запис в чергу."""
    appointment = Appointment(
        user_id=user.id,
        phone=phone,
        service_group_id=service_group_id,
        service_group_name=service_group_name,
        appointment_date=appointment_date,
        appointment_time=appointment_time,
        platform=platform,
        status=AppointmentStatus.PENDING,
    )
    db.add(appointment)
    await db.flush()
    return appointment


async def confirm_appointment(
    db: AsyncSession,
    appointment: Appointment,
    ticket_number: str,
    queue_booking_id: str,
) -> Appointment:
    """Підтверджує запис після отримання талону від системи черги."""
    appointment.ticket_number = ticket_number
    appointment.queue_booking_id = queue_booking_id
    appointment.status = AppointmentStatus.CONFIRMED
    db.add(appointment)
    await db.flush()
    return appointment


async def cancel_appointment(
    db: AsyncSession,
    appointment: Appointment,
    reason: str | None = None,
) -> Appointment:
    """Скасовує запис."""
    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancel_reason = reason
    db.add(appointment)
    await db.flush()
    return appointment


async def get_appointment_by_booking_id(
    db: AsyncSession,
    booking_id: str,
) -> Appointment | None:
    result = await db.execute(
        select(Appointment).where(
            Appointment.queue_booking_id == booking_id
        )
    )
    return result.scalar_one_or_none()


async def get_user_active_appointment(
    db: AsyncSession,
    phone: str,
) -> Appointment | None:
    from sqlalchemy import text
    result = await db.execute(
        text("""
            SELECT id, user_id, phone, service_group_id, service_group_name,
                   appointment_date, appointment_time, ticket_number,
                   queue_booking_id, status, platform, cancel_reason,
                   created_at, updated_at
            FROM appointments
            WHERE phone = :phone
              AND status IN ('pending', 'confirmed')
            ORDER BY appointment_date DESC
            LIMIT 1
        """),
        {"phone": phone}
    )
    row = result.fetchone()
    if not row:
        return None

    # Отримуємо через ORM
    from sqlalchemy import select
    result2 = await db.execute(
        select(Appointment).where(
            Appointment.phone == phone,
            Appointment.queue_booking_id == row.queue_booking_id,
        )
    )
    return result2.scalar_one_or_none()