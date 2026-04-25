from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import date


def phone_confirm_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Так, вірно", callback_data="phone_confirm"),
        InlineKeyboardButton(text="✏️ Змінити", callback_data="phone_change"),
    )
    return builder.as_markup()


def services_kb(services: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        # callback_data Telegram: ліміт 64 байти. Передаємо тільки id,
        # імʼя дістаємо з services_map у FSM state.
        builder.row(
            InlineKeyboardButton(
                text=service.name,
                callback_data=f"service:{service.id}",
            )
        )
    builder.row(InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel"))
    return builder.as_markup()


def dates_kb(slots: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        d = slot.date
        label = d.strftime("%d.%m.%Y (%a)").replace(
            "Mon", "Пн").replace("Tue", "Вт").replace("Wed", "Ср").replace(
            "Thu", "Чт").replace("Fri", "Пт")
        builder.row(
            InlineKeyboardButton(
                text=label,
                callback_data=f"date:{d.isoformat()}",
            )
        )
    builder.row(InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel"))
    return builder.as_markup()


def times_kb(times: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    buttons = [
        InlineKeyboardButton(text=t, callback_data=f"time:{t}")
        for t in times
    ]
    builder.add(*buttons)
    builder.adjust(4)
    builder.row(InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel"))
    return builder.as_markup()


def confirm_appointment_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Підтвердити", callback_data="appointment_confirm"),
        InlineKeyboardButton(text="❌ Скасувати", callback_data="cancel"),
    )
    return builder.as_markup()


def main_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📝 Записатись в чергу", callback_data="start_appointment")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Мій запис", callback_data="my_appointment")
    )
    return builder.as_markup()
    

def request_phone_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Поділитись номером", request_contact=True)],
            [KeyboardButton(text="❌ Скасувати")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )