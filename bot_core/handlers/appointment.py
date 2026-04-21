from datetime import date, datetime
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, Contact
from aiogram.fsm.context import FSMContext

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
from bot_core.keyboards.appointment import (
    phone_confirm_kb,
    services_kb,
    dates_kb,
    times_kb,
    confirm_appointment_kb,
    main_menu_kb,
)
from core.database import get_session
from core.services.user_service import set_user_phone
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

import logging

logger = logging.getLogger(__name__)
router = Router()


# ── Старт запису ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "start_appointment")
async def start_appointment(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer(
        msg.ASK_PHONE,
        reply_markup=request_phone_kb(),
    )
    await state.set_state(AppointmentFlow.waiting_phone)
    await callback.answer()

# ── Отримуємо телефон ─────────────────────────────────────────────────────────

@router.message(AppointmentFlow.waiting_phone, F.contact)
async def process_contact(message: Message, state: FSMContext):
    phone = normalize_phone(message.contact.phone_number)

    if not phone:
        await message.answer(msg.INVALID_PHONE)
        return

    from aiogram.types import ReplyKeyboardRemove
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
    # Якщо користувач ввів номер вручну
    if message.text == "❌ Скасувати":
        from aiogram.types import ReplyKeyboardRemove
        await state.clear()
        await message.answer(
            msg.CANCEL_PROMPT,
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    phone = normalize_phone(message.text or "")

    if not phone:
        await message.answer(msg.INVALID_PHONE)
        return

    from aiogram.types import ReplyKeyboardRemove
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


@router.callback_query(AppointmentFlow.confirm_phone, F.data == "phone_change")
async def phone_change(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(msg.ASK_PHONE)
    await state.set_state(AppointmentFlow.waiting_phone)
    await callback.answer()


@router.callback_query(AppointmentFlow.confirm_phone, F.data == "phone_confirm")
async def phone_confirmed(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    phone = data["phone"]
    user = data.get("user")

    # Зберігаємо телефон користувача в БД
    async with get_session() as db:
        from core.services.user_service import get_user_by_phone
        db_user = data.get("db_user_id")

        # Отримуємо user з state або шукаємо в БД
        # user_id зберігається middleware при старті
        user_id = data.get("user_id")
        if user_id:
            from sqlalchemy import select
            from core.models.user import User
            result = await db.execute(
                select(User).where(User.id == user_id)
            )
            db_user = result.scalar_one_or_none()
            if db_user:
                await set_user_phone(db, db_user, phone)

    # Отримуємо групи послуг
    try:
        services = await queue_client.get_service_groups()
    except Exception as e:
        logger.error(f"Error fetching service groups: {e}")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)
        await state.clear()
        await callback.answer()
        return

    await state.update_data(phone=phone)
    await callback.message.edit_text(
        msg.CHOOSE_SERVICE,
        reply_markup=services_kb(services),
    )
    await state.set_state(AppointmentFlow.choosing_service)
    await callback.answer()


# ── Вибір послуги ─────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_service, F.data.startswith("service:"))
async def process_service(callback: CallbackQuery, state: FSMContext):
    _, service_id, service_name = callback.data.split(":", 2)
    await state.update_data(service_id=service_id, service_name=service_name)

    # Отримуємо доступні слоти
    today = date.today()
    from datetime import timedelta
    date_to = today + timedelta(days=settings.booking_days_ahead)

    try:
        slots = await queue_client.get_available_slots(service_id, today, date_to)
    except Exception as e:
        logger.error(f"Error fetching slots: {e}")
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
    # Зберігаємо слоти для наступного кроку
    await state.update_data(slots={s.date.isoformat(): s.times for s in slots})
    await state.set_state(AppointmentFlow.choosing_date)
    await callback.answer()


# ── Вибір дати ────────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_date, F.data.startswith("date:"))
async def process_date(callback: CallbackQuery, state: FSMContext):
    chosen_date = callback.data.split(":")[1]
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
    await callback.answer()


# ── Вибір часу ────────────────────────────────────────────────────────────────

@router.callback_query(AppointmentFlow.choosing_time, F.data.startswith("time:"))
async def process_time(callback: CallbackQuery, state: FSMContext):
    # Беремо все після першого "time:" щоб не різати час по ":"
    chosen_time = callback.data[5:]  # відрізаємо "time:"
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
    chosen_time = data["chosen_time"]
    platform_str = data.get("platform", "telegram")
    platform = Platform.TELEGRAM if platform_str == "telegram" else Platform.VIBER
    user_id = data.get("user_id")

    await callback.message.edit_text("⏳ Створюємо ваш запис...")

    try:
        # Перевіряємо чи нема вже запису на цей день
        async with get_session() as db:
            already = await has_appointment_today(db, phone, chosen_date)
            if already:
                active = await get_user_active_appointment(db, phone)
                await callback.message.edit_text(
                    msg.ALREADY_HAS_APPOINTMENT.format(
                        ticket=active.ticket_number or "—",
                        service=active.service_group_name,
                        time=active.appointment_time.strftime("%H:%M"),
                    )
                )
                 # Спочатку зберігаємо phone, потім очищаємо стан FSM але не дані
                await state.set_state(None)  # скидаємо тільки стан, не дані
                return

            # Отримуємо user з БД
            from sqlalchemy import select
            from core.models.user import User
            result = await db.execute(select(User).where(User.id == user_id))
            db_user = result.scalar_one_or_none()

            if not db_user:
                await callback.message.edit_text(msg.APPOINTMENT_ERROR)
                await state.clear()
                await callback.answer()
                return

            # Створюємо запис в нашій БД
            appointment = await create_appointment(
                db=db,
                user=db_user,
                phone=phone,
                service_group_id=service_id,
                service_group_name=service_name,
                appointment_date=chosen_date,
                appointment_time=datetime.strptime(chosen_time, "%H:%M").time(),
                platform=platform,
            )

            # Надсилаємо бронювання до системи черги
            booking = await queue_client.create_booking(
                phone=phone,
                group_id=service_id,
                booking_date=chosen_date,
                booking_time=chosen_time,
            )

            # Підтверджуємо в нашій БД
            await confirm_appointment(
                db=db,
                appointment=appointment,
                ticket_number=booking.ticket_number,
                queue_booking_id=booking.booking_id,
            )

        await callback.message.edit_text(
            msg.APPOINTMENT_SUCCESS.format(
                service=service_name,
                date=chosen_date.strftime("%d.%m.%Y"),
                time=chosen_time,
                ticket=booking.ticket_number,
            ),
            reply_markup=main_menu_kb(),
        )

    except Exception as e:
        logger.error(f"Error creating appointment: {e}")
        await callback.message.edit_text(msg.APPOINTMENT_ERROR)

    await state.clear()
    await state.update_data(phone=phone)
    await state.clear()
    await callback.answer()


# ── Скасування в будь-якому стані ────────────────────────────────────────────

@router.callback_query(F.data == "cancel")
async def cancel_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        msg.CANCEL_PROMPT,
        reply_markup=main_menu_kb(),
    )
    await callback.answer()