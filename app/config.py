"""Application configuration and settings management."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # Database
    DATABASE_URL: str = "postgresql+psycopg://localhost:5432/whatsapp_broker"

    # Gemini LLM
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # 360Messenger WhatsApp API
    WHATSAPP_360_API_KEY: str
    WHATSAPP_360_BASE_URL: str = "https://api.360messenger.com"
    WHATSAPP_360_SEND_MESSAGE_PATH: str = "/sendMessage/{api_key}"

    # Webhook Security
    WEBHOOK_SECRET: Optional[str] = None

    # Server Settings
    DEBUG: bool = False

    class Config:
        """Pydantic config."""

        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """
    Get application settings (singleton via LRU cache).

    Returns:
        Settings: Cached settings instance.
    """
    return Settings()
