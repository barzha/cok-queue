import logging
from fastapi import FastAPI, Request, Response
from viberbot.api.messages import TextMessage
from viberbot.api.viber_requests import (
    ViberConversationStartedRequest,
    ViberMessageRequest,
    ViberSubscribedRequest,
)

from viber_bot.bot import viber
from bot_core.messages import uk as msg
from viber_bot.keyboards.viber import main_menu_kb

logger = logging.getLogger(__name__)
app = FastAPI()


@app.post("/viber/webhook")
async def viber_webhook(request: Request):
    body = await request.body()
    
    # Порожній запит — просто підтверджуємо що живі
    if not body:
        return Response(content='{"status":0}', media_type="application/json")
    
    signature = request.headers.get("X-Viber-Content-Signature", "")

    #if not viber.verify_signature(body, signature):
     #   return Response(status_code=403)

    try:
        viber_request = viber.parse_request(body)
    except Exception as e:
        logger.info(f"Viber request type: {type(viber_request).__name__}")
        logger.error(f"Failed to parse Viber request: {e}, body: {body}")
        return Response(content='{"status":0}', media_type="application/json")

    if isinstance(viber_request, ViberConversationStartedRequest):
        user_id = viber_request.user.id
        user_name = viber_request.user.name
        from viber_bot.fsm import handle_viber_update
        await handle_viber_update(user_id, user_name, "welcome")

    elif isinstance(viber_request, ViberSubscribedRequest):
        user_id = viber_request.user.id
        user_name = viber_request.user.name
        from viber_bot.fsm import handle_viber_update
        await handle_viber_update(user_id, user_name, "welcome")

    return Response(content='{"status":0}', media_type="application/json")


async def handle_message(viber_request: ViberMessageRequest):
    sender_id = viber_request.sender.id
    logger.info(f"Viber message: sender={sender_id}, text={repr(message_text)}, contact={contact_phone}")
    message_text = viber_request.message.text if hasattr(viber_request.message, "text") else ""

    contact_phone = None
    msg_obj = viber_request.message
    if hasattr(msg_obj, "contact") and msg_obj.contact:
        contact = msg_obj.contact
        if isinstance(contact, dict):
            contact_phone = contact.get("phone_number")
        else:
            contact_phone = getattr(contact, "phone_number", None)

    from viber_bot.fsm import handle_viber_update
    await handle_viber_update(sender_id, viber_request.sender.name, message_text, contact_phone=contact_phone)