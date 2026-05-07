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
    import urllib.request
    import json
    
    data = json.dumps({
        'url': settings.viber_webhook_url,
        'event_types': [
            'subscribed', 'unsubscribed', 'conversation_started', 'message'
        ],
        'send_name': True,
        'send_photo': True,
    }).encode('utf-8')

    req = urllib.request.Request(
        'https://chatapi.viber.com/pa/set_webhook',
        data=data,
        headers={
            'X-Viber-Auth-Token': settings.viber_bot_token,
            'Content-Type': 'application/json',
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
            logger.info(f"Viber webhook response: {result}")
            if result.get('status') == 0:
                logger.info("Viber webhook registered successfully")
            else:
                logger.warning(f"Viber webhook registration issue: {result}")
    except Exception as e:
        logger.error(f"Viber webhook registration failed: {e}")
        # Не падаємо — сервер все одно запускається

async def main():
    logger.info("Starting Viber bot...")
    config = uvicorn.Config(
        app=app,
        host="0.0.0.0",
        port=8001,
        log_level="info",
    )
    server = uvicorn.Server(config)
    
    # Запускаємо сервер і реєструємо webhook після старту
    async def startup_and_register():
        await asyncio.sleep(2)  # чекаємо поки сервер підніметься
        register_webhook()
    
    asyncio.create_task(startup_and_register())
    await server.serve()


if __name__ == "__main__":
    asyncio.run(main())
