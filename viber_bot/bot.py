from viberbot import Api
from viberbot.api.bot_configuration import BotConfiguration
from core.config import settings

viber = Api(BotConfiguration(
    name=settings.viber_bot_name,
    avatar="",
    auth_token=settings.viber_bot_token,
))