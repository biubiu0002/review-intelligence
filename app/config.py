from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    github_token: str = ""

    # LLM — OpenAI-compatible endpoint (used for relearn / candidate generation)
    llm_api_key: str = ""
    llm_base_url: str = "https://cc.yiwen.lu/api/v1"
    llm_model: str = "gpt-5.4"

    database_url: str = "sqlite:///./data/review_intelligence.db"
    exports_dir: str = "./exports"
    host: str = "127.0.0.1"
    port: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    @property
    def db_path(self) -> Path:
        url = self.database_url
        if url.startswith("sqlite:///"):
            return Path(url.removeprefix("sqlite:///"))
        return Path("./data/review_intelligence.db")

    @property
    def exports_path(self) -> Path:
        return Path(self.exports_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()
