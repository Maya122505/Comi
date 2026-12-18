"""Environment-only configuration; importing the app never opens a database."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    database_url: str = field(default="", repr=False)
    gemini_api_key: str = field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"

    @classmethod
    def from_env(cls):
        app_env = os.getenv("APP_ENV", "development")
        if app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        return cls(
            app_env=app_env,
            database_url=os.getenv("DATABASE_URL", ""),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
            or "gemini-2.5-flash",
        )
