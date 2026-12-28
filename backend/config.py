"""Application settings. Everything sensitive comes from environment variables."""

from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

from paths import BASE_DIR, MODEL_PATH

load_dotenv(BASE_DIR / ".env")
log = logging.getLogger("creditguard")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _load_secret_key() -> tuple[str, bool]:
    configured = os.getenv("SECRET_KEY")
    if configured:
        return configured, False
    key_file = BASE_DIR / ".secret_key"
    try:
        if key_file.exists() and key_file.read_text().strip():
            return key_file.read_text().strip(), True
        key = secrets.token_urlsafe(48)
        key_file.write_text(key)
        key_file.chmod(0o600)
        return key, True
    except OSError:
        return secrets.token_urlsafe(48), True


class Config:
    APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
    IS_PRODUCTION = APP_ENV in {"prod", "production"}
    DEBUG = _bool("FLASK_DEBUG", False)
    LOG_FORMAT = os.getenv("LOG_FORMAT", "json" if IS_PRODUCTION else "text").strip().lower()
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))

    # Signs login tokens. If SECRET_KEY is not set, one is created once and kept in
    # backend/.secret_key, so people are not logged out every time the server restarts.
    SECRET_KEY, SECRET_KEY_WAS_GENERATED = _load_secret_key()
    TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", str(8 * 3600)))

    # Set TRUST_PROXY_COUNT=1 when running behind a single reverse proxy (Nginx/ALB).
    TRUST_PROXY_COUNT = int(os.getenv("TRUST_PROXY_COUNT", "0"))

    # PostgreSQL if DATABASE_URL is set (postgresql://user:pass@host:5432/dbname),
    # otherwise a local SQLite file.
    DATABASE_URL = os.getenv("DATABASE_URL", "")
    DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "creditguard.db"))
    DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "1"))
    DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "10"))
    MODEL_PATH = Path(os.getenv("MODEL_PATH", MODEL_PATH))
    # Optional explicit SHA-256 pin for the model artifact. If empty, a sidecar
    # "<model_path>.sha256" file is verified when present.
    MODEL_SHA256 = os.getenv("MODEL_SHA256", "").strip().lower()
    REQUIRE_MODEL_CHECKSUM = _bool("REQUIRE_MODEL_CHECKSUM", IS_PRODUCTION)

    # During development the frontend may run on any local port (5173, 5174, 3000, 4173 ...).
    # In production, localhost CORS is disabled by default unless explicitly opted in.
    CORS_ALLOW_LOCALHOST = _bool("CORS_ALLOW_LOCALHOST", not IS_PRODUCTION)
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if o.strip()
    ]

    # Fail-closed employee sign-up: set EMPLOYEE_INVITE_CODE to allow employee signup,
    # or explicitly opt in with ALLOW_OPEN_EMPLOYEE_SIGNUP=true (non-production only).
    EMPLOYEE_INVITE_CODE = os.getenv("EMPLOYEE_INVITE_CODE", "")
    ALLOW_OPEN_EMPLOYEE_SIGNUP = _bool("ALLOW_OPEN_EMPLOYEE_SIGNUP", False)

    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_HOST = os.getenv("MAIL_HOST", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))

    LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "8"))
    LOGIN_LOCK_SECONDS = int(os.getenv("LOGIN_LOCK_SECONDS", "600"))
    LOGIN_MAX_TRACKED_KEYS = int(os.getenv("LOGIN_MAX_TRACKED_KEYS", "10000"))

    MAX_CONTENT_LENGTH = 64 * 1024  # requests are tiny JSON documents
