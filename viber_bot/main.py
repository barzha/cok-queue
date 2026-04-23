import asyncio
import logging
import uvicorn

from viber_bot.webhook import app
from viber_bot.bot import viber
from core.config import settings
from core.database import engine
from core.redis_client import close_redis

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def register_webhook():
    """Реєструємо webhook в Viber."""
    from viberbot.api.bot_configuration import BotConfiguration
    response = viber.set_webhook(settings.viber_webhook_url)
    logger.info(f"Viber webhook registered: {response}")


async def main():
    logger.info("Starting Viber bot...")
    register_webhook()

    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=8001,
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


if __name__ == "__main__":
    asyncio.run(main())