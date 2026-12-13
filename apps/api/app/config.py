from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DenkByte API"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173"

    database_url: str = "postgresql+psycopg://denkbyte:denkbyte@localhost:5432/denkbyte"

    # Signs the demo login cookie. Fine for a prototype, not for real accounts.
    session_secret: str = "change-me-in-env"
    # postgres | sqlite | memory
    checkpointer: str = "postgres"
    sqlite_checkpoint_path: str = "checkpoints.sqlite"
    # Delay between agent progress messages so the graph is watchable with the instant mock LLM.
    demo_pacing_ms: int = 900
    content_dir: str = "../../content"
    # Demo switch for the failure path: "reviewer" = bad first answer then fine, "reviewer:fail" = never valid.
    demo_fault: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
