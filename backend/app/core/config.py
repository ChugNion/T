from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env from backend/ or repo root when running locally
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            _BACKEND_DIR / ".env",
            _REPO_ROOT / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "trend-hunter-api"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    # PostgreSQL (async driver for FastAPI)
    database_url: str = (
        "postgresql+asyncpg://trendhunter:trendhunter@localhost:5432/trendhunter"
    )
    # Sync driver for Alembic migrations
    database_url_sync: str = (
        "postgresql://trendhunter:trendhunter@localhost:5432/trendhunter"
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Reserved for later milestones (not used in M1)
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    # Reddit transport: json (public .json) | praw (OAuth SDK)
    reddit_transport: str = "json"
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "trend-hunter-agent/0.1 by YOUR_REDDIT_USERNAME"
    reddit_watch_subreddits: str = "SaaS,Entrepreneur,startups"
    reddit_max_retries: int = 3
    reddit_retry_base_delay: float = 1.0
    reddit_min_request_interval: float = 0.0
    reddit_default_fetch_limit: int = 25
    # JSON transport (stricter rate limits — default 1 req/sec)
    reddit_json_base_url: str = "https://www.reddit.com"
    reddit_json_timeout: float = 30.0
    reddit_json_min_request_interval: float = 1.0
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def watch_subreddit_list(self) -> list[str]:
        return [s.strip() for s in self.reddit_watch_subreddits.split(",") if s.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
