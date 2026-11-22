"""Environment-backed settings for the local LingaIA application."""

from dataclasses import dataclass
import os


DEFAULT_FRONTEND_ORIGIN = "http://localhost:5173"


@dataclass(frozen=True)
class Settings:
    """Runtime settings that are safe to load without external services."""

    frontend_origin: str = DEFAULT_FRONTEND_ORIGIN
    app_title: str = "LingaIA Backend"
    app_version: str = "0.1.0"
    database_url: str = "sqlite:///./lingaia.db"

    @classmethod
    def from_environment(cls) -> "Settings":
        frontend_origin = os.getenv("FRONTEND_ORIGIN", DEFAULT_FRONTEND_ORIGIN).strip()
        return cls(
            frontend_origin=frontend_origin or DEFAULT_FRONTEND_ORIGIN,
            app_title=os.getenv("APP_TITLE", cls.app_title).strip() or cls.app_title,
            app_version=os.getenv("APP_VERSION", cls.app_version).strip() or cls.app_version,
            database_url=os.getenv("DATABASE_URL", cls.database_url).strip() or cls.database_url,
        )


settings = Settings.from_environment()
