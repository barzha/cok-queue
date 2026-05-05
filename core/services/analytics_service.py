import json
import logging
from core.database import get_session
from core.models.bot_event import BotEvent

logger = logging.getLogger(__name__)


async def track_event(
    platform: str,
    event_type: str,
    user_id: int | None = None,
    phone: str | None = None,
    **data,
):
    """Записати подію в БД. Не кидає винятки — аналітика не має ламати бота."""
    try:
        async with get_session() as db:
            event = BotEvent(
                user_id=user_id,
                platform=platform,
                event_type=event_type,
                phone=phone,
                event_data=json.dumps(data, ensure_ascii=False) if data else None,
            )
            db.add(event)
            await db.commit()
    except Exception as e:
        logger.error(f"Analytics error: {e}")