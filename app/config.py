"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the DukaanSaathi AI MVP."""

    app_name: str = os.getenv("APP_NAME", "DukaanSaathi AI MVP")
    database_path: str = os.getenv("DATABASE_PATH", "dukaansaathi.db")
    api_bearer_token: str = os.getenv("API_BEARER_TOKEN", "dukaansaathi-demo-token")
    demo_store_id: str = os.getenv("DEMO_STORE_ID", "STORE-001")
    demo_store_name: str = os.getenv("DEMO_STORE_NAME", "Mahesh General Store")
    demo_budget_limit: float = float(os.getenv("DEMO_BUDGET_LIMIT", "10000.0"))


def get_settings() -> Settings:
    """Return current settings instance (reads env dynamically for tests)."""
    return Settings(
        app_name=os.getenv("APP_NAME", "DukaanSaathi AI MVP"),
        database_path=os.getenv("DATABASE_PATH", "dukaansaathi.db"),
        api_bearer_token=os.getenv("API_BEARER_TOKEN", "dukaansaathi-demo-token"),
        demo_store_id=os.getenv("DEMO_STORE_ID", "STORE-001"),
        demo_store_name=os.getenv("DEMO_STORE_NAME", "Mahesh General Store"),
        demo_budget_limit=float(os.getenv("DEMO_BUDGET_LIMIT", "10000.0")),
    )

