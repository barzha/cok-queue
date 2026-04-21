from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TGUser

from core.database import get_session
from core.services.user_service import get_or_create_telegram_user


class UserMiddleware(BaseMiddleware):
    """
    Автоматично створює або знаходить користувача в БД
    при кожному оновленні. Додає user_id в FSM state.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tg_user: TGUser | None = data.get("event_from_user")

        if tg_user and not tg_user.is_bot:
            async with get_session() as db:
                user = await get_or_create_telegram_user(
                    db=db,
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                )
                data["db_user"] = user

            # Зберігаємо user_id в FSM state щоб хендлери мали доступ
            state = data.get("state")
            if state:
                fsm_data = await state.get_data()
                if "user_id" not in fsm_data:
                    await state.update_data(
                        user_id=user.id,
                        platform="telegram",
                    )

        return await handler(event, data)