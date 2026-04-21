from aiogram import Router

from bot_core.handlers.start import router as start_router
from bot_core.handlers.appointment import router as appointment_router

main_router = Router()
main_router.include_router(start_router)
main_router.include_router(appointment_router)