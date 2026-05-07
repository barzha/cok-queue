import json
import logging
from fastapi import FastAPI, Request, Response
from bot_core.messages import uk as msg
from viber_bot.keyboards.viber import main_menu_kb

logger = logging.getLogger(__name__)
app = FastAPI()


@app.post("/viber/webhook")
async def viber_webhook(request: Request):
    body = await request.body()

    if not body:
        return Response(content='{"status":0}', media_type="application/json")

    try:
        data = json.loads(body)
    except Exception as e:
        logger.error(f"Failed to parse JSON: {e}")
        return Response(content='{"status":0}', media_type="application/json")

    event = data.get("event")
    logger.info(f"Viber event: {event}")

    from viber_bot.fsm import handle_viber_update

    if event in ("conversation_started", "subscribed"):
        user = data.get("user", {})
        user_id = user.get("id")
        user_name = user.get("name", "")
        logger.info(f"Viber {event}: user={user_id}")
        if user_id:
            await handle_viber_update(user_id, user_name, "welcome")

    elif event == "message":
        sender = data.get("sender", {})
        sender_id = sender.get("id")
        sender_name = sender.get("name", "")
        message = data.get("message", {})
        message_text = message.get("text", "")
        contact = message.get("contact", {})
        contact_phone = contact.get("phone_number") if contact else None
        logger.info(f"Viber message: sender={sender_id}, text={repr(message_text)}")
        if sender_id:
            await handle_viber_update(sender_id, sender_name, message_text, contact_phone=contact_phone)

    return Response(content='{"status":0}', media_type="application/json")
