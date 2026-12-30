from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    azure_openai_base_url: str
    chat_deployment: str
    chat_temperature: float | None = None
    embedding_deployment: str
    azure_token_scope: str = "https://ai.azure.com/.default"

    @field_validator("chat_temperature", mode="before")
    @classmethod
    def _blank_temperature_is_unset(cls, value: object) -> object:
        return None if value == "" else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
