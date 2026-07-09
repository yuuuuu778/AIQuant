from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Quant Research OS"
    app_version: str = "0.1.0-sprint1"
    environment: str = "local"
    database_url: str = Field(default="sqlite:///./aiquant.db", alias="AIQUANT_DATABASE_URL")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()

