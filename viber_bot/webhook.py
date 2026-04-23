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
    signature = request.headers.get("X-Viber-Content-Signature", "")

    viber_request = viber.parse_request(body)

    # Webhook verification event — пропускаємо перевірку підпису
    if hasattr(viber_request, 'event') and viber_request.event == 'webhook':
        return Response(content='{"status":0}', media_type="application/json")

    if not viber.verify_signature(body, signature):
        return Response(status_code=403)

    if isinstance(viber_request, ViberConversationStartedRequest):
        viber.send_messages(viber_request.sender.id, [
            TextMessage(text=msg.WELCOME, keyboard=main_menu_kb())
        ])

    elif isinstance(viber_request, ViberSubscribedRequest):
        viber.send_messages(viber_request.sender.id, [
            TextMessage(text=msg.WELCOME, keyboard=main_menu_kb())
        ])

    elif isinstance(viber_request, ViberMessageRequest):
        await handle_message(viber_request)

    return Response(content='{"status":0}', media_type="application/json")
    

async def handle_message(viber_request: ViberMessageRequest):
    sender_id = viber_request.sender.id
    message_text = viber_request.message.text if hasattr(viber_request.message, "text") else ""

    # Передаємо в FSM обробник
    from viber_bot.fsm import handle_viber_update
    await handle_viber_update(sender_id, viber_request.sender.name, message_text)