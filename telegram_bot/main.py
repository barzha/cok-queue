import asyncio
import logging

from aiogram import Bot, Dispatcher

from telegram_bot.bot import create_bot, create_dispatcher
from telegram_bot.handlers.router import main_router
from telegram_bot.middlewares.user_middleware import UserMiddleware
from core.redis_client import close_redis
from core.database import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    bot: Bot = create_bot()
    dp: Dispatcher = create_dispatcher()

    # Підключаємо middleware
    dp.update.middleware(UserMiddleware())

    # Підключаємо роутери
    dp.include_router(main_router)

    logger.info("Starting Telegram bot...")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        await close_redis()
        await engine.dispose()
        logger.info("Telegram bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())