from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # OpenAI
    openai_api_key: str
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # Slack
    slack_bot_token: str = ""
    slack_app_token: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://cpnh:cpnh@localhost:5432/cpnh"

    # Application
    data_dir: Path = Path("./data")
    jwt_secret: str = "change-me-to-a-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24  # 24 hours

    @property
    def pdf_dir(self) -> Path:
        return self.data_dir / "pdfs"

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "")


settings = Settings()  # type: ignore[call-arg]
