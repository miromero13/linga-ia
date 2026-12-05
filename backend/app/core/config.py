"""Environment-backed settings for the local LingaIA application."""

from dataclasses import dataclass, field
import os

from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()


DEFAULT_FRONTEND_ORIGIN = "http://localhost:5173"


def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> tuple[int, bool]:
    raw = os.getenv(name)
    if raw is None:
        return default, True
    try:
        value = int(raw)
    except ValueError:
        return default, False
    return (value, True) if minimum <= value <= maximum else (default, False)


def _safe_provider_setting(name: str, default: str, maximum: int = 80) -> tuple[str, bool]:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default, True
    value = raw.strip()
    safe = len(value) <= maximum and all(char.isascii() and (char.isalnum() or char in "._-") for char in value)
    return (value, True) if safe else (default, False)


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
    openai_api_key: str = field(default="", repr=False)
    openai_realtime_model: str = "gpt-realtime-2.1-mini"
    openai_realtime_voice: str = "marin"
    openai_realtime_max_session_seconds: int = 300
    openai_realtime_idle_timeout_seconds: int = 30
    translator_context_ttl_seconds: int = 120
    translator_max_calls_per_minute: int = 6
    translator_configuration_valid: bool = True
    openai_transcription_model: str = "gpt-transcribe"
    openai_translation_model: str = "gpt-6-luna"
    openai_speech_model: str = "gpt-4o-mini-tts"
    openai_speech_voice: str = "marin"
    pipeline_configuration_valid: bool = True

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
        max_session, max_session_valid = _bounded_int("OPENAI_REALTIME_MAX_SESSION_SECONDS", 300, 10, 1800)
        idle_limit, idle_limit_valid = _bounded_int("OPENAI_REALTIME_IDLE_TIMEOUT_SECONDS", 30, 5, 600)
        context_ttl, context_ttl_valid = _bounded_int("TRANSLATOR_CONTEXT_TTL_SECONDS", 120, 30, 600)
        call_limit, call_limit_valid = _bounded_int("TRANSLATOR_MAX_CALLS_PER_MINUTE", 6, 1, 60)
        if idle_limit > max_session:
            idle_limit_valid = False
            idle_limit = 30
        model, model_valid = _safe_provider_setting("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1-mini")
        voice, voice_valid = _safe_provider_setting("OPENAI_REALTIME_VOICE", "marin")
        translator_configuration_valid = all((max_session_valid, idle_limit_valid, context_ttl_valid, call_limit_valid, model_valid, voice_valid))
        transcription_model, transcription_valid = _safe_provider_setting("OPENAI_TRANSCRIPTION_MODEL", "gpt-transcribe")
        translation_model, translation_valid = _safe_provider_setting("OPENAI_TRANSLATION_MODEL", "gpt-6-luna")
        speech_model, speech_valid = _safe_provider_setting("OPENAI_SPEECH_MODEL", "gpt-4o-mini-tts")
        speech_voice, speech_voice_valid = _safe_provider_setting("OPENAI_SPEECH_VOICE", "marin")
        default_audit_path = "/tmp/audit.enc" if os.getenv("VERCEL") else cls.audit_storage_path
        return cls(
            frontend_origin=frontend_origin or DEFAULT_FRONTEND_ORIGIN,
            app_title=os.getenv("APP_TITLE", cls.app_title).strip() or cls.app_title,
            app_version=os.getenv("APP_VERSION", cls.app_version).strip() or cls.app_version,
            database_url=os.getenv("DATABASE_URL", cls.database_url).strip() or cls.database_url,
            jwt_secret_key=jwt_secret_key,
            audit_encryption_key=audit_encryption_key,
            audit_view_key=audit_view_key,
            audit_storage_path=os.getenv("AUDIT_STORAGE_PATH", default_audit_path).strip() or default_audit_path,
            jwt_issuer=os.getenv("JWT_ISSUER", cls.jwt_issuer).strip() or cls.jwt_issuer,
            jwt_audience=os.getenv("JWT_AUDIENCE", cls.jwt_audience).strip() or cls.jwt_audience,
            access_token_minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", str(cls.access_token_minutes))),
            refresh_token_days=int(os.getenv("REFRESH_TOKEN_DAYS", str(cls.refresh_token_days))),
            refresh_cookie_name=os.getenv("REFRESH_COOKIE_NAME", cls.refresh_cookie_name).strip() or cls.refresh_cookie_name,
            secure_cookies=secure_cookies,
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_realtime_model=model,
            openai_realtime_voice=voice,
            openai_realtime_max_session_seconds=max_session,
            openai_realtime_idle_timeout_seconds=idle_limit,
            translator_context_ttl_seconds=context_ttl,
            translator_max_calls_per_minute=call_limit,
            translator_configuration_valid=translator_configuration_valid,
            openai_transcription_model=transcription_model,
            openai_translation_model=translation_model,
            openai_speech_model=speech_model,
            openai_speech_voice=speech_voice,
            pipeline_configuration_valid=all((transcription_valid, translation_valid, speech_valid, speech_voice_valid)),
        )


settings = Settings.from_environment()
