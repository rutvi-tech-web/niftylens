from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "NiftyLens API"
    ENVIRONMENT: str = "development"
    FRONTEND_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:5500", "null"]
    REDIS_URL: str = "redis://localhost:6379/0"
    GEMINI_API_KEY: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
