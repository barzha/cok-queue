"""
Viber FSM — стани зберігаються в Redis.
"""
import json
import logging
import asyncio
from datetime import date, datetime, timedelta

import requests

from core.redis_client import get_redis
from core.database import get_session
from core.services.user_service import get_or_create_viber_user, set_user_phone
from core.services.appointment_service import (
    has_appointment_today,
    create_appointment,
    confirm_appointment,
    get_user_active_appointment,
)
from core.services.queue_api_client import queue_client
from core.utils.phone import normalize_phone
from core.models.appointment import Platform
from core.config import settings
from core.services.analytics_service import track_event
from bot_core.messages import uk as msg
from viber_bot.keyboards.viber import (
    main_menu_kb,
    confirm_phone_kb,
    request_phone_kb,
    services_kb,
    dates_kb,
    times_kb,
    confirm_appointment_kb,
)

logger = logging.getLogger(__name__)


def send(user_id: str, text: str, keyboard: dict = None):
    payload = {
        "receiver": user_id,
        "min_api_version": 3,
        "type": "text",
        "text": text,
    }
    if keyboard:
        payload["keyboard"] = keyboard

    requests.post(
        "https://chatapi.viber.com/pa/send_message",
        json=payload,
        headers={"X-Viber-Auth-Token": settings.viber_bot_token},
    )


async def get_state(user_id: str) -> str | None:
    redis = get_redis()
    return await redis.get(f"viber:state:{user_id}")


async def set_state(user_id: str, state: str | None):
    redis = get_redis()
    if state is None:
        await redis.delete(f"viber:state:{user_id}")
    else:
        await redis.set(f"viber:state:{user_id}", state, ex=3600)


async def get_data(user_id: str) -> dict:
    redis = get_redis()
    val = await redis.get(f"viber:data:{user_id}")
    if val:
        return json.loads(val)
    return {}


async def update_data(sender_id: str, **kwargs):
    redis = get_redis()
    data = await get_data(sender_id)
    data.update(kwargs)
    await redis.set(f"viber:data:{sender_id}", json.dumps(data), ex=3600)


async def clear_state(user_id: str):
    redis = get_redis()
    await redis.delete(f"viber:state:{user_id}")
    await redis.delete(f"viber:data:{user_id}")


async def handle_viber_update(sender_id: str, sender_name: str, text: str, contact_phone: str | None = None):
    """Головний обробник повідомлень Viber."""
    try:
        async with get_session() as db:
            user = await get_or_create_viber_user(
                db=db,
                viber_id=sender_id,
                viber_name=sender_name,
            )
            user_id = user.id

        await update_data(sender_id, db_user_id=user_id, platform="viber")

        state = await get_state(sender_id)

        if text == "welcome":
            send(sender_id, msg.WELCOME, main_menu_kb())
            return

        if text == "start_appointment":
            await cmd_start_appointment(sender_id, user_id)
            return

        if text == "my_appointment":
            await cmd_my_appointment(sender_id, user_id)
            return

        if text == "cancel":
            await cmd_cancel(sender_id, user_id)
            return

        if state == "waiting_phone":
            if contact_phone:
                await process_phone(sender_id, contact_phone, user_id)
            else:
                send(sender_id,
                     "⚠️ Будь ласка, натисніть кнопку нижче щоб поділитися номером телефону.",
                     request_phone_kb())

        elif state == "confirm_phone":
            if text == "phone_confirm":
                await phone_confirmed(sender_id, user_id)
            elif text == "phone_change":
                await cmd_start_appointment(sender_id, user_id)

        elif state == "choosing_service":
            if text.startswith("service:"):
                await process_service(sender_id, text)

        elif state == "choosing_date":
            if text.startswith("date:"):
                await process_date(sender_id, text)

        elif state == "choosing_time":
            if text.startswith("time:"):
                await process_time(sender_id, text)

        elif state == "confirming_appointment":
            if text == "appointment_confirm":
                await appointment_confirm(sender_id, user_id)

        else:
            send(sender_id, msg.WELCOME, main_menu_kb())

    except Exception as e:
        logger.error(f"Viber handler error: {e}", exc_info=True)
        send(sender_id, msg.APPOINTMENT_ERROR, main_menu_kb())


async def cmd_start_appointment(sender_id: str, user_id: int):
    await clear_state(sender_id)
    asyncio.create_task(track_event("viber", "appointment_start", user_id=user_id))

    # Перевіряємо чи є вже телефон в БД
    if user_id:
        from sqlalchemy import select
        from core.models.user import User
        async with get_session() as db:
            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()
            if db_user and db_user.phone:
                # Телефон є — одразу до вибору послуги
                try:
                    services = await queue_client.get_service_groups()
                except Exception as e:
                    logger.error(f"Error fetching services: {e}")
                    send(sender_id, msg.APPOINTMENT_ERROR, main_menu_kb())
                    return

                services_map = {str(s.id): s.name for s in services}
                await update_data(sender_id,
                    phone=db_user.phone,
                    services_map=services_map,
                    db_user_id=user_id,
                    platform="viber",
                )
                await set_state(sender_id, "choosing_service")
                send(sender_id, msg.CHOOSE_SERVICE, services_kb(services))
                return

    await set_state(sender_id, "waiting_phone")
    send(sender_id, msg.ASK_PHONE_VIBER, request_phone_kb())


async def cmd_cancel(sender_id: str, user_id: int = None):
    asyncio.create_task(track_event("viber", "cancel", user_id=user_id))
    await clear_state(sender_id)
    send(sender_id, msg.CANCEL_PROMPT, main_menu_kb())


async def cmd_my_appointment(sender_id: str, user_id: int):
    from sqlalchemy import select
    from core.models.user import User
    from core.models.appointment import Appointment

    asyncio.create_task(track_event("viber", "my_appointments", user_id=user_id))

    async with get_session() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user or not user.phone:
            send(sender_id, "У вас ще немає активних записів.", main_menu_kb())
            return

        result = await db.execute(
            select(Appointment)
            .where(
                Appointment.phone == user.phone,
                Appointment.status.in_(["pending", "confirmed"]),
                Appointment.appointment_date >= date.today(),
            )
            .order_by(Appointment.appointment_date.asc())
        )
        appointments = result.scalars().all()

    if not appointments:
        send(sender_id, "У вас немає активних майбутніх записів.", main_menu_kb())
        return

    text = "📋 Ваші записи:\n\n"
    for i, a in enumerate(appointments, 1):
        text += (
            f"{i}. 📅 {a.appointment_date.strftime('%d.%m.%Y')} о {a.appointment_time.strftime('%H:%M')}\n"
            f"   🗂 {a.service_group_name}\n"
            f"   🎫 Талон: {a.ticket_number or 'очікується'}\n\n"
        )

    send(sender_id, text, main_menu_kb())


async def process_phone(sender_id: str, text: str, user_id: int):
    phone = normalize_phone(text)
    if not phone:
        send(sender_id, msg.INVALID_PHONE)
        return

    await update_data(sender_id, phone=phone)
    await set_state(sender_id, "confirm_phone")
    asyncio.create_task(track_event("viber", "phone_entered", user_id=user_id))
    send(sender_id, msg.CONFIRM_PHONE.format(phone=phone), confirm_phone_kb())


async def phone_confirmed(sender_id: str, user_id: int):
    data = await get_data(sender_id)
    phone = data.get("phone")

    async with get_session() as db:
        from sqlalchemy import select
        from core.models.user import User
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user:
            await set_user_phone(db, user, phone)

    try:
        services = await queue_client.get_service_groups()
    except Exception as e:
        logger.error(f"Error fetching services: {e}")
        send(sender_id, msg.APPOINTMENT_ERROR, main_menu_kb())
        return

    services_map = {str(s.id): s.name for s in services}
    await update_data(sender_id, services_map=services_map)
    await set_state(sender_id, "choosing_service")
    asyncio.create_task(track_event("viber", "phone_confirmed", user_id=user_id, phone=phone))
    send(sender_id, msg.CHOOSE_SERVICE, services_kb(services))


async def process_service(sender_id: str, text: str):
    service_id = text.split(":", 1)[1]
    data = await get_data(sender_id)
    services_map = data.get("services_map", {})
    service_name = services_map.get(service_id, "")

    await update_data(sender_id, service_id=service_id, service_name=service_name)

    today = date.today()
    date_to = today + timedelta(days=settings.booking_days_ahead)

    try:
        slots = await queue_client.get_available_slots(service_id, today, date_to)
    except Exception as e:
        logger.error(f"Error fetching slots: {e}")
        send(sender_id, msg.APPOINTMENT_ERROR, main_menu_kb())
        return

    if not slots:
        send(sender_id, msg.NO_SLOTS, main_menu_kb())
        await clear_state(sender_id)
        return

    asyncio.create_task(track_event("viber", "service_select", user_id=data.get("db_user_id"),
                                    service_id=service_id, service_name=service_name))
    await update_data(sender_id, slots={s.date.isoformat(): s.times for s in slots})
    await set_state(sender_id, "choosing_date")
    send(sender_id, msg.CHOOSE_DATE.format(service=service_name), dates_kb(slots))


async def process_date(sender_id: str, text: str):
    chosen_date = text.split(":", 1)[1]
    data = await get_data(sender_id)
    slots = data.get("slots", {})
    times = slots.get(chosen_date, [])

    if not times:
        send(sender_id, msg.NO_SLOTS, main_menu_kb())
        await clear_state(sender_id)
        return

    asyncio.create_task(track_event("viber", "date_select", user_id=data.get("db_user_id"), date=chosen_date))
    await update_data(sender_id, chosen_date=chosen_date)
    await set_state(sender_id, "choosing_time")
    send(sender_id, msg.CHOOSE_TIME.format(date=chosen_date), times_kb(times))


async def process_time(sender_id: str, text: str):
    chosen_time = text[5:]
    data = await get_data(sender_id)
    asyncio.create_task(track_event("viber", "time_select", user_id=data.get("db_user_id"), time=chosen_time))
    await update_data(sender_id, chosen_time=chosen_time)
    await set_state(sender_id, "confirming_appointment")
    send(sender_id,
        msg.CONFIRM_APPOINTMENT.format(
            service=data["service_name"],
            date=data["chosen_date"],
            time=chosen_time,
            phone=data["phone"],
        ),
        confirm_appointment_kb(),
    )


async def appointment_confirm(sender_id: str, user_id: int):
    data = await get_data(sender_id)
    phone = data["phone"]
    service_id = data["service_id"]
    service_name = data["service_name"]
    chosen_date = date.fromisoformat(data["chosen_date"])
    chosen_time = data["chosen_time"]

    send(sender_id, "⏳ Створюємо ваш запис...")

    try:
        async with get_session() as db:
            already = await has_appointment_today(db, phone, chosen_date)
            if already:
                active = await get_user_active_appointment(db, phone)
                asyncio.create_task(track_event("viber", "duplicate_booking", user_id=user_id))
                send(sender_id,
                    msg.ALREADY_HAS_APPOINTMENT.format(
                        ticket=active.ticket_number or "—",
                        service=active.service_group_name,
                        time=active.appointment_time.strftime("%H:%M"),
                    ),
                    main_menu_kb(),
                )
                await clear_state(sender_id)
                return

            from sqlalchemy import select
            from core.models.user import User
            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()

        # Бронюємо в АСТОР
        booking = await queue_client.create_booking(
            phone=phone,
            group_id=service_id,
            booking_date=chosen_date,
            booking_time=chosen_time,
            group_name=service_name,
        )

        # Записуємо в БД
        async with get_session() as db:
            result = await db.execute(
                __import__('sqlalchemy', fromlist=['select']).select(
                    __import__('core.models.user', fromlist=['User']).User
                ).where(
                    __import__('core.models.user', fromlist=['User']).User.id == user_id
                )
            )
            db_user = result.scalar_one_or_none()

            appointment = await create_appointment(
                db=db,
                user=db_user,
                phone=phone,
                service_group_id=service_id,
                service_group_name=service_name,
                appointment_date=chosen_date,
                appointment_time=datetime.strptime(chosen_time, "%H:%M").time(),
                platform=Platform.VIBER,
            )

            await confirm_appointment(
                db=db,
                appointment=appointment,
                ticket_number=booking.ticket_number,
                queue_booking_id=booking.booking_id,
            )

        asyncio.create_task(track_event("viber", "booking_success", user_id=user_id,
                                        phone=phone, ticket=booking.ticket_number, service=service_name))
        send(sender_id,
            msg.APPOINTMENT_SUCCESS.format(
                service=service_name,
                date=chosen_date.strftime("%d.%m.%Y"),
                time=chosen_time,
                ticket=booking.ticket_number,
            ),
            main_menu_kb(),
        )

    except Exception as e:
        logger.error(f"Error creating appointment: {e}", exc_info=True)
        asyncio.create_task(track_event("viber", "booking_error", user_id=user_id, error=str(e)))
        send(sender_id, msg.APPOINTMENT_ERROR, main_menu_kb())

    await clear_state(sender_id)