from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Database ---
    database_url: str = Field(..., description="PostgreSQL async URL")

    # --- Redis ---
    redis_url: str = Field(default="redis://localhost:6379/0")

    # --- Telegram ---
    telegram_bot_token: str = Field(..., description="Telegram Bot API token")

    # --- Viber ---
    viber_bot_token: str = Field(..., description="Viber Bot API token")
    viber_bot_name: str = Field(default="ЦОК Черкасиобленерго")
    viber_webhook_url: str = Field(..., description="Public HTTPS URL for Viber webhook")

    # --- Зовнішній API черги ---
    queue_api_base_url: str = Field(..., description="Base URL зовнішнього API черги")
    queue_api_host: str = Field(default="", description="Host header override for queue API requests (e.g. the virtual host behind the proxy)")
    queue_api_key: str = Field(..., description="API ключ для авторизації в API черги")
    queue_api_timeout: int = Field(default=10)
    queue_terminal_key: str = Field(default="", description="Ключ термінала системи черги")
    queue_cok_name: str = Field(default="", description="Service center name sent in booking payload")
    queue_cok_address: str = Field(default="", description="Service center address sent in booking payload")

    # --- Наш API ---
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    api_secret_key: str = Field(..., description="Секрет для HMAC підпису вебхуків")
    queue_system_api_key: str = Field(..., description="API ключ для розробників черги")

    # --- Налаштування запису ---
    booking_days_ahead: int = Field(default=14)
    timezone: str = Field(default="Europe/Kiev")

    # --- Середовище ---
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()