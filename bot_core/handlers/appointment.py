from datetime import date, datetime, timedelta
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from sqlalchemy import select

from bot_core.keyboards.appointment import (
    phone_confirm_kb,
    request_phone_kb,
    services_kb,
    dates_kb,
    times_kb,
    confirm_appointment_kb,
    main_menu_kb,
)
from bot_core.states import AppointmentFlow
from bot_core.messages import uk as msg
from core.database import get_session
from core.models.user import User
from core.models.appointment import Platform
from core.services.user_service import set_user_phone
from core.services.appointment_service import (
    has_appointment_on_date,
    create_appointment,
    get_user_active_appointment,
)
from core.services.queue_api_client import queue_client, QueueApiError
from core.utils.phone import normalize_phone
from core.config import settings
from core.services.analytics_service import track_event

import logging

logger = logging.getLogger(__name__)
router = Router()


def _parse_time(value: str):
    """Перетворює "HH:MM" або "H:MM" → datetime.time."""
    h, m = value.strip().split(":", 1)
    return datetime.strptime(f"{int(h):02d}:{int(m):02d}", "%H:%M").time()


# ── Старт запису ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "start_appointment")
async def start_appointment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()  # читаємо ДО очищення
    await state.clear()
    user_id = data.get("user_id")

# Перевіряємо чи є вже телефон в БД 
    if user_id:
        async with get_session() as db:
            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()
            if db_user and db_user.phone:
                # Телефон є — одразу до вибору послуги
                services = await queue_client.get_service_groups()
                services_map = {str(s.id): s.name for s in services}
                await state.update_data(
                    phone=db_user.phone,
                    services_map=services_map,
                    user_id=user_id,
                )
                await callback.message.answer(
                    msg.CHOOSE_SERVICE,
                    reply_markup=services_kb(services),
                )
                await state.set_state(AppointmentFlow.choosing_service)
                await track_event("telegram", "appointment_start", user_id=user_id)
                await callback.answer()
                return

    await callback.message.answer(
        msg.ASK_PHONE,
        reply_markup=request_phone_kb(),
    )
    await state.set_state(AppointmentFlow.waiting_phone)
    await track_event("telegram", "appointment_start", user_id=data.get("user_id"))
    await callback.answer()


# ── Отримуємо телефон ─────────────────────────────────────────────────────────

@router.message(AppointmentFlow.waiting_phone, F.contact)
async def process_contact(message: Message, state: FSMContext):
    phone = normalize_phone(message.contact.phone_number)

    if not phone:
        await message.answer(msg.INVALID_PHONE)
        return

    await state.update_data(phone=phone)
    await message.answer(
        msg.CONFIRM_PHONE.format(phone=phone),
        reply_markup=ReplyKeyboardRemove(),
    )
    await message.answer(
        "Підтвердіть номер:",
        reply_markup=phone_confirm_kb(),
    )
    await state.set_state(AppointmentFlow.confirm_phone)


@router.message(AppointmentFlow.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    # Ручний ввід заборонено — тільки через кнопку "Поділитись номером"
    if message.text == "❌ Скасувати":
        await state.clear()
        await message.answer(
            msg.CANCEL_PROMPT,
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    await message.answer(
        "⚠️ Будь ласка, використовуйте кнопку '📱 Поділитись номером' для передачі номеру телефону.\n\n"
        "Це необхідно для підтвердження вашої особи.",
        reply_markup=request_phone_kb(),
    )


@router.callback_query(AppointmentFlow.confirm_phone, F.data == "phone_change")
async def phone_change(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(msg.ASK_PHONE)
    await state.set_state(AppointmentFlow.waiting_phone)
    await callback.answer()


@router.callback_query(AppointmentFlow.confirm_phone, F.data == "phone_confirm")
async def phone_confirmed(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    phone = data["phone"]
    user_id = data.get("user_id")

    # Зберігаємо телефон користувача в БД
    if user_id:
        async with get_session() as db:
            result = await db.execute(
                select(User).where(User.id == user_id)
            )
            db_user = result.scalar_one_or_none()
            if db_user:
                await set_user_phone(db, db_user, phone)

    # Отримуємо групи послуг
    try:
        services = await queue_client.get_service_groups()
    except (QueueApiError, Exception) as e:
        logger.error(f"Error fetching service groups: {e}")
        await track_event("telegram", "error", user_id=user_id, error="fetch_services_failed")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    services_map = {str(s.id): s.name for s in services}

    await state.update_data(phone=phone, services_map=services_map)
    await callback.message.edit_text(
        msg.CHOOSE_SERVICE,
        reply_markup=services_kb(services),
    )
    await state.set_state(AppointmentFlow.choosing_service)
    await track_event("telegram", "phone_confirmed", user_id=user_id, phone=phone)
    await callback.answer()


# ── Вибір послуги ─────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_service, F.data.startswith("service:"))
async def process_service(callback: CallbackQuery, state: FSMContext):
    service_id = callback.data.split(":", 1)[1]
    data = await state.get_data()
    services_map = data.get("services_map", {})
    service_name = services_map.get(service_id)

    if not service_name:
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    await state.update_data(service_id=service_id, service_name=service_name)

    today = date.today()
    date_to = today + timedelta(days=settings.booking_days_ahead)

    try:
        slots = await queue_client.get_available_slots(service_id, today, date_to)
    except (QueueApiError, Exception) as e:
        logger.error(f"Error fetching slots: {e}")
        await track_event("telegram", "error", user_id=data.get("user_id"), error="fetch_slots_failed")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    if not slots:
        await callback.message.edit_text(msg.NO_SLOTS)
        await state.clear()
        await callback.answer()
        return

    await callback.message.edit_text(
        msg.CHOOSE_DATE.format(service=service_name),
        reply_markup=dates_kb(slots),
    )
    await state.update_data(slots={s.date.isoformat(): s.times for s in slots})
    await state.set_state(AppointmentFlow.choosing_date)
    await track_event("telegram", "service_select", user_id=data.get("user_id"), service_id=service_id, service_name=service_name)
    await callback.answer()


# ── Вибір дати ────────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_date, F.data.startswith("date:"))
async def process_date(callback: CallbackQuery, state: FSMContext):
    chosen_date = callback.data.split(":", 1)[1]
    data = await state.get_data()
    slots = data.get("slots", {})
    times = slots.get(chosen_date, [])

    if not times:
        await callback.message.edit_text(msg.NO_SLOTS)
        await state.clear()
        await callback.answer()
        return

    await state.update_data(chosen_date=chosen_date)
    await callback.message.edit_text(
        msg.CHOOSE_TIME.format(date=chosen_date),
        reply_markup=times_kb(times),
    )
    await state.set_state(AppointmentFlow.choosing_time)
    await track_event("telegram", "date_select", user_id=data.get("user_id"), date=chosen_date)
    await callback.answer()


# ── Вибір часу ────────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_time, F.data.startswith("time:"))
async def process_time(callback: CallbackQuery, state: FSMContext):
    chosen_time = callback.data[len("time:"):]
    data = await state.get_data()

    await state.update_data(chosen_time=chosen_time)
    await callback.message.edit_text(
        msg.CONFIRM_APPOINTMENT.format(
            service=data["service_name"],
            date=data["chosen_date"],
            time=chosen_time,
            phone=data["phone"],
        ),
        reply_markup=confirm_appointment_kb(),
    )
    await state.set_state(AppointmentFlow.confirming_appointment)
    await track_event("telegram", "time_select", user_id=data.get("user_id"), time=chosen_time)
    await callback.answer()


# ── Фінальне підтвердження ────────────────────────────────────────────────────

@router.callback_query(
    AppointmentFlow.confirming_appointment,
    F.data == "appointment_confirm"
)
async def appointment_confirm(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    phone = data["phone"]
    service_id = data["service_id"]
    service_name = data["service_name"]
    chosen_date = date.fromisoformat(data["chosen_date"])
    chosen_time_str = data["chosen_time"]
    platform_str = data.get("platform", "telegram")
    platform = Platform.TELEGRAM if platform_str == "telegram" else Platform.VIBER
    user_id = data.get("user_id")

    await callback.message.edit_text("⏳ Створюємо ваш запис...")

    try:
        chosen_time_obj = _parse_time(chosen_time_str)
    except ValueError as e:
        logger.error(f"Invalid time format '{chosen_time_str}': {e}")
        await track_event("telegram", "error", user_id=user_id, error="invalid_time_format")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    # ── Крок 1: перевіряємо чи нема вже запису на цей день ──────────────────
    try:
        async with get_session() as db:
            already = await has_appointment_on_date(db, phone, chosen_date)
            if already:
                active = await get_user_active_appointment(db, phone)
                await callback.message.edit_text(
                    msg.ALREADY_HAS_APPOINTMENT.format(
                        ticket=active.ticket_number or "—",
                        service=active.service_group_name,
                        time=active.appointment_time.strftime("%H:%M"),
                    ),
                    reply_markup=main_menu_kb(),
                )
                await track_event("telegram", "duplicate_booking", user_id=user_id, date=str(chosen_date))
                await state.clear()
                await callback.answer()
                return

            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()
            if not db_user:
                await callback.message.edit_text(msg.APPOINTMENT_ERROR)
                await track_event("telegram", "error", user_id=user_id, error="user_not_found")
                await state.clear()
                await callback.answer()
                return
    except Exception as e:
        logger.error(f"Error during pre-booking check: {e}")
        await track_event("telegram", "error", user_id=user_id, error="pre_booking_check_failed")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    # ── Крок 2: бронюємо в АСТОР ────────────────────────────────────────────
    try:
        booking = await queue_client.create_booking(
            phone=phone,
            group_id=service_id,
            booking_date=chosen_date,
            booking_time=chosen_time_str,
            group_name=service_name,
        )
    except QueueApiError as e:
        logger.error(f"Queue API rejected booking: {e}")
        await track_event("telegram", "error", user_id=user_id, error=f"queue_api_error: {e}")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return
    except Exception as e:
        logger.error(f"Unexpected error calling queue API: {e}")
        await track_event("telegram", "error", user_id=user_id, error="queue_api_unexpected")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    # ── Крок 3: записуємо у нашу БД ─────────────────────────────────────────
    try:
        async with get_session() as db:
            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()
            if not db_user:
                logger.error(
                    f"User {user_id} disappeared between pre-check and insert; "
                    f"booking {booking.booking_id} зависла в АСТОР"
                )
                await callback.message.edit_text(msg.APPOINTMENT_ERROR)
                await state.clear()
                await callback.answer()
                return

            appointment = await create_appointment(
                db=db,
                user=db_user,
                phone=phone,
                service_group_id=service_id,
                service_group_name=service_name,
                appointment_date=chosen_date,
                appointment_time=chosen_time_obj,
                platform=platform,
            )
            appointment.ticket_number = booking.ticket_number
            appointment.queue_booking_id = booking.booking_id
            from core.models.appointment import AppointmentStatus
            appointment.status = AppointmentStatus.CONFIRMED
            db.add(appointment)
            await db.flush()

        await callback.message.edit_text(
            msg.APPOINTMENT_SUCCESS.format(
                service=service_name,
                date=chosen_date.strftime("%d.%m.%Y"),
                time=chosen_time_str,
                ticket=booking.ticket_number,
            ),
            reply_markup=main_menu_kb(),
        )
        await track_event("telegram", "booking_success", user_id=user_id, phone=phone,
                          ticket=booking.ticket_number, service=service_name)

    except Exception as e:
        logger.error(
            f"Local DB write failed after successful АСТОР booking "
            f"{booking.booking_id} (ticket {booking.ticket_number}): {e}"
        )
        await callback.message.edit_text(
            msg.APPOINTMENT_SUCCESS.format(
                service=service_name,
                date=chosen_date.strftime("%d.%m.%Y"),
                time=chosen_time_str,
                ticket=booking.ticket_number,
            ),
            reply_markup=main_menu_kb(),
        )
        await track_event("telegram", "booking_success_db_error", user_id=user_id,
                          ticket=booking.ticket_number, error=str(e))

    await state.clear()
    await callback.answer()


# ── Скасування в будь-якому стані ────────────────────────────────────────────

@router.callback_query(F.data == "cancel")
async def cancel_handler(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await track_event("telegram", "cancel", user_id=data.get("user_id"))
    await state.clear()
    await callback.message.edit_text(
        msg.CANCEL_PROMPT,
        reply_markup=main_menu_kb(),
    )
    await callback.answer()