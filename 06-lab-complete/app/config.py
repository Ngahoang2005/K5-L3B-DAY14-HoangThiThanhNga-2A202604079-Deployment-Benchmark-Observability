"""12-Factor configuration loaded from environment or a local .env file."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    port: int = int(os.getenv("PORT", "8000"))
    environment: str = os.getenv("ENVIRONMENT", "development")
    agent_api_key: str = os.getenv("AGENT_API_KEY", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    rate_limit_per_minute: int = max(1, int(os.getenv("RATE_LIMIT_PER_MINUTE", "60")))
    daily_budget_usd: float = float(
        os.getenv("DAILY_BUDGET_USD", os.getenv("MONTHLY_BUDGET_USD", "1.0"))
    )


settings = Settings()
