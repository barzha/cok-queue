from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot_core.messages import uk as msg
from bot_core.keyboards.appointment import main_menu_kb

router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(msg.WELCOME, reply_markup=main_menu_kb())


@router.callback_query(F.data == "my_appointment")
async def my_appointment_handler(
    callback: CallbackQuery,
    state: FSMContext,
):
    from core.database import get_session
    from core.services.appointment_service import get_user_active_appointment
    from sqlalchemy import select
    from core.models.user import User

    data = await state.get_data()
    user_id = data.get("user_id")

    if not user_id:
        await callback.message.answer(
            "Будь ласка, почніть з команди /start",
            reply_markup=main_menu_kb(),
        )
        await callback.answer()
        return

    async with get_session() as db:
        # Отримуємо phone з БД по user_id
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user or not user.phone:
            await callback.message.answer(
                "У вас ще немає активних записів.\n\nЗапишіться через кнопку нижче.",
                reply_markup=main_menu_kb(),
            )
            await callback.answer()
            return

        appointment = await get_user_active_appointment(db, user.phone)

    if not appointment:
        await callback.message.answer(
            "У вас ще немає активних записів.",
            reply_markup=main_menu_kb(),
        )
    else:
        await callback.message.answer(
            f"📋 Ваш поточний запис:\n\n"
            f"🗂 Послуга: {appointment.service_group_name}\n"
            f"📅 Дата: {appointment.appointment_date.strftime('%d.%m.%Y')}\n"
            f"🕐 Час: {appointment.appointment_time.strftime('%H:%M')}\n"
            f"🎫 Талон: {appointment.ticket_number or 'очікується'}\n"
            f"📊 Статус: {appointment.status.value}",
            reply_markup=main_menu_kb(),
        )
    await callback.answer()