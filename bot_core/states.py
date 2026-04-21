from aiogram.fsm.state import State, StatesGroup


class AppointmentFlow(StatesGroup):
    waiting_phone = State()        # Очікуємо номер телефону
    confirm_phone = State()        # Підтверджуємо номер
    choosing_service = State()     # Вибір групи послуг
    choosing_date = State()        # Вибір дати
    choosing_time = State()        # Вибір часу
    confirming_appointment = State()  # Фінальне підтвердження