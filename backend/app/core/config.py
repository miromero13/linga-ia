"""Environment-backed settings for the local LingaIA application."""

from dataclasses import dataclass
import os

from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()


DEFAULT_FRONTEND_ORIGIN = "http://localhost:5173"


@dataclass(frozen=True)
class Settings:
    """Runtime settings that are safe to load without external services."""

    frontend_origin: str = DEFAULT_FRONTEND_ORIGIN
    app_title: str = "LingaIA Backend"
    app_version: str = "0.1.0"
    database_url: str = "postgresql+psycopg://ilseromero@localhost:5432/lingaia"
    jwt_secret_key: str = ""
    audit_encryption_key: str = ""
    audit_view_key: str = ""
    audit_storage_path: str = "data/audit.enc"
    jwt_issuer: str = "lingaia"
    jwt_audience: str = "lingaia-client"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    refresh_cookie_name: str = "lingaia_refresh_token"
    secure_cookies: bool = False
    translation_model_id: str = "facebook/nllb-200-distilled-600M"
    translation_device: str = "cpu"

    @classmethod
    def from_environment(cls) -> "Settings":
        frontend_origin = os.getenv("FRONTEND_ORIGIN", DEFAULT_FRONTEND_ORIGIN).strip()
        jwt_secret_key = os.getenv("JWT_SECRET_KEY", "").strip()
        app_environment = os.getenv("APP_ENV", "development").strip().lower()
        secure_cookies = os.getenv("SECURE_COOKIES", "false").lower() == "true"
        if len(jwt_secret_key) < 32:
            raise ValueError("JWT_SECRET_KEY must be configured with at least 32 characters.")
        audit_encryption_key = os.getenv("AUDIT_ENCRYPTION_KEY", "").strip()
        audit_view_key = os.getenv("AUDIT_VIEW_KEY", "").strip()
        if not audit_encryption_key:
            raise ValueError("AUDIT_ENCRYPTION_KEY must be configured.")
        if not audit_view_key:
            raise ValueError("AUDIT_VIEW_KEY must be configured.")
        if audit_encryption_key == audit_view_key:
            raise ValueError("AUDIT_ENCRYPTION_KEY and AUDIT_VIEW_KEY must be different.")
        try:
            Fernet(audit_encryption_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValueError("AUDIT_ENCRYPTION_KEY must be a valid Fernet key.") from exc
        if app_environment in {"staging", "production"} and not secure_cookies:
            raise ValueError("SECURE_COOKIES=true is required outside local development.")
        return cls(
            frontend_origin=frontend_origin or DEFAULT_FRONTEND_ORIGIN,
            app_title=os.getenv("APP_TITLE", cls.app_title).strip() or cls.app_title,
            app_version=os.getenv("APP_VERSION", cls.app_version).strip() or cls.app_version,
            database_url=os.getenv("DATABASE_URL", cls.database_url).strip() or cls.database_url,
            jwt_secret_key=jwt_secret_key,
            audit_encryption_key=audit_encryption_key,
            audit_view_key=audit_view_key,
            audit_storage_path=os.getenv("AUDIT_STORAGE_PATH", cls.audit_storage_path).strip() or cls.audit_storage_path,
            jwt_issuer=os.getenv("JWT_ISSUER", cls.jwt_issuer).strip() or cls.jwt_issuer,
            jwt_audience=os.getenv("JWT_AUDIENCE", cls.jwt_audience).strip() or cls.jwt_audience,
            access_token_minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", str(cls.access_token_minutes))),
            refresh_token_days=int(os.getenv("REFRESH_TOKEN_DAYS", str(cls.refresh_token_days))),
            refresh_cookie_name=os.getenv("REFRESH_COOKIE_NAME", cls.refresh_cookie_name).strip() or cls.refresh_cookie_name,
            secure_cookies=secure_cookies,
            translation_model_id=os.getenv("TRANSLATION_MODEL_ID", cls.translation_model_id).strip() or cls.translation_model_id,
            translation_device=os.getenv("TRANSLATION_DEVICE", cls.translation_device).strip() or cls.translation_device,
        )


settings = Settings.from_environment()
