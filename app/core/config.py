from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # PostgreSQL
    postgres_db: str = "shramii_db"
    postgres_user: str = "shramii_user"
    postgres_password: str
    postgres_host: str = "localhost"
    postgres_port: int = 5437

    # MongoDB
    mongo_root_username: str
    mongo_root_password: str
    mongo_host: str = "localhost"
    mongo_port: int = 27017

    # Gemini
    google_api_key: str

    # LangSmith
    langsmith_tracing: bool = True
    langsmith_api_key: str | None = None
    langsmith_project: str = "shramii-voice-agent"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def postgres_url(self) -> str:
        password = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{self.postgres_user}:"
            f"{password}@{self.postgres_host}:"
            f"{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def mongo_url(self) -> str:
        username = quote_plus(self.mongo_root_username)
        password = quote_plus(self.mongo_root_password)

        return (
            f"mongodb://{username}:{password}@"
            f"{self.mongo_host}:{self.mongo_port}/"
            "?authSource=admin"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()