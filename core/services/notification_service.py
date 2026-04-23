import logging

from core.models.appointment import Appointment, AppointmentStatus, Platform
from core.models.user import User

logger = logging.getLogger(__name__)

_STATUS_TEXTS: dict[AppointmentStatus, str] = {
    AppointmentStatus.CONFIRMED: (
        "✅ Ваш запис підтверджено!\n\n"
        "📋 Послуга: {service}\n"
        "📅 Дата: {date}\n"
        "🕐 Час: {time}\n"
        "🎫 Номер талону: {ticket}"
    ),
    AppointmentStatus.CANCELLED: (
        "❌ Ваш запис скасовано.\n\n"
        "📋 Послуга: {service}\n"
        "📅 Дата: {date}\n"
        "🕐 Час: {time}"
    ),
    AppointmentStatus.MISSED: (
        "⚠️ Ваш час прийому минув.\n\n"
        "📋 Послуга: {service}\n"
        "📅 Дата: {date}\n"
        "🕐 Час: {time}\n\n"
        "Для повторного запису скористайтесь ботом."
    ),
    AppointmentStatus.COMPLETED: (
        "✅ Ваш візит завершено.\n\n"
        "📋 Послуга: {service}\n"
        "📅 Дата: {date}\n"
        "Дякуємо за звернення до ЦОК!"
    ),
}


async def notify_user(appointment: Appointment, user: User) -> None:
    template = _STATUS_TEXTS.get(appointment.status)
    if not template:
        return

    text = template.format(
        service=appointment.service_group_name,
        date=appointment.appointment_date.strftime("%d.%m.%Y"),
        time=appointment.appointment_time.strftime("%H:%M"),
        ticket=appointment.ticket_number or "—",
    )

    if appointment.platform == Platform.TELEGRAM and user.telegram_id:
        await _send_telegram(user.telegram_id, text)
    elif appointment.platform == Platform.VIBER and user.viber_id:
        _send_viber(user.viber_id, text)


async def _send_telegram(telegram_id: int, text: str) -> None:
    from aiogram import Bot
    from core.config import settings
    bot = Bot(token=settings.telegram_bot_token)
    try:
        await bot.send_message(chat_id=telegram_id, text=text)
    except Exception as e:
        logger.error(f"Telegram notification failed for {telegram_id}: {e}")
    finally:
        await bot.session.close()


def _send_viber(viber_id: str, text: str) -> None:
    from viberbot import Api
    from viberbot.api.bot_configuration import BotConfiguration
    from viberbot.api.messages import TextMessage
    from core.config import settings
    try:
        api = Api(BotConfiguration(
            name=settings.viber_bot_name,
            avatar="",
            auth_token=settings.viber_bot_token,
        ))
        api.send_messages(viber_id, [TextMessage(text=text)])
    except Exception as e:
        logger.error(f"Viber notification failed for {viber_id}: {e}")
