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
    DEBUG = _bool("FLASK_DEBUG", False)
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))

    # Signs login tokens. If SECRET_KEY is not set, one is created once and kept in
    # backend/.secret_key, so people are not logged out every time the server restarts.
    SECRET_KEY, SECRET_KEY_WAS_GENERATED = _load_secret_key()
    TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", str(8 * 3600)))

    # PostgreSQL if DATABASE_URL is set (postgresql://user:pass@host:5432/dbname),
    # otherwise a local SQLite file.
    DATABASE_URL = os.getenv("DATABASE_URL", "")
    DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "creditguard.db"))
    MODEL_PATH = Path(os.getenv("MODEL_PATH", MODEL_PATH))

    # During development the frontend may run on any local port (5173, 5174, 3000, 4173 ...).
    # Set CORS_ALLOW_LOCALHOST=false in production and list your real origin in CORS_ORIGINS.
    CORS_ALLOW_LOCALHOST = _bool("CORS_ALLOW_LOCALHOST", True)
    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if o.strip()
    ]

    # Anyone can register as a customer. Employees need this code from the bank.
    EMPLOYEE_INVITE_CODE = os.getenv("EMPLOYEE_INVITE_CODE", "")

    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_HOST = os.getenv("MAIL_HOST", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))

    LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "8"))
    LOGIN_LOCK_SECONDS = int(os.getenv("LOGIN_LOCK_SECONDS", "600"))

    MAX_CONTENT_LENGTH = 64 * 1024  # requests are tiny JSON documents
