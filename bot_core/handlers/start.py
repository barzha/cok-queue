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
    from sqlalchemy import select
    from core.models.user import User
    from core.models.appointment import Appointment, AppointmentStatus
    from datetime import date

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
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user or not user.phone:
            await callback.message.answer(
                "У вас ще немає активних записів.",
                reply_markup=main_menu_kb(),
            )
            await callback.answer()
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
        await callback.message.answer(
            "У вас немає активних майбутніх записів.",
            reply_markup=main_menu_kb(),
        )
    else:
        text = "📋 Ваші записи:\n\n"
        for i, a in enumerate(appointments, 1):
            text += (
                f"{i}. 📅 {a.appointment_date.strftime('%d.%m.%Y')} о {a.appointment_time.strftime('%H:%M')}\n"
                f"   🗂 {a.service_group_name}\n"
                f"   🎫 Талон: {a.ticket_number or 'очікується'}\n\n"
            )
        await callback.message.answer(text, reply_markup=main_menu_kb())

    await callback.answer()