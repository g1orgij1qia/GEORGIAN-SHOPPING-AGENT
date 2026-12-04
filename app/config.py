from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    app_secret: str = os.getenv("APP_SECRET") or secrets.token_urlsafe(48)
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-6.2-sol")
    payment_provider: str = os.getenv("PAYMENT_PROVIDER", "mock_sandbox")
    tbc_ecom_base_url: str | None = os.getenv("TBC_ECOM_BASE_URL")
    tbc_api_key: str | None = os.getenv("TBC_API_KEY")
    tbc_client_id: str | None = os.getenv("TBC_CLIENT_ID")
    tbc_client_secret: str | None = os.getenv("TBC_CLIENT_SECRET")
    geocoder_url: str = os.getenv("GEOCODER_URL", "https://nominatim.openstreetmap.org/search")
    geocoder_user_agent: str = os.getenv("GEOCODER_USER_AGENT", "GeorgianShoppingAgent/0.7.1 (replace-with-contact-email)")
    overpass_url: str | None = os.getenv("OVERPASS_URL") or None
    overpass_user_agent: str = os.getenv("OVERPASS_USER_AGENT", os.getenv("GEOCODER_USER_AGENT", "GeorgianShoppingAgent/0.7.1 (replace-with-contact-email)"))
    database_path: Path = Path(os.getenv("DATABASE_PATH", str(DATA_DIR / "agent.sqlite3")))
    session_cookie_secure: bool = _bool("SESSION_COOKIE_SECURE", os.getenv("APP_ENV", "development").lower() == "production")
    max_chat_chars: int = int(os.getenv("MAX_CHAT_CHARS", "3000"))
    allowed_origins: tuple[str, ...] = tuple(
        item.strip() for item in os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",") if item.strip()
    )


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)


# Production must use a stable, private signing key supplied by the deployment secret store.
if settings.app_env.lower() == "production":
    configured_secret = os.getenv("APP_SECRET", "")
    if len(configured_secret) < 32:
        raise RuntimeError(
            "Production გარემოში APP_SECRET აუცილებელია და მინიმუმ 32 სიმბოლო უნდა იყოს; "
            "ავტომატურად გენერირებული დროებითი გასაღები production-ისთვის დაუშვებელია"
        )
