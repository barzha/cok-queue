from fastapi import FastAPI
from contextlib import asynccontextmanager

from core.database import engine
from api.routers import webhooks, appointments


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="COK Queue Bot API",
    description="API для інтеграції з системою електронної черги ЦОК",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(webhooks.router, prefix="/api/v1")
app.include_router(appointments.router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}