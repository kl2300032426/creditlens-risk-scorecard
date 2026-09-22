"""Password hashing, signed login tokens, access decorators and login throttling."""

from __future__ import annotations

import hashlib
import hmac
import re
import time
from functools import wraps

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

_LEGACY_SHA256 = re.compile(r"^[0-9a-f]{64}$")


# --------------------------------------------------------------------------
# Passwords
# --------------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Salted, slow hash (scrypt via Werkzeug)."""
    return generate_password_hash(password)


def verify_password(password: str, stored: str) -> tuple[bool, bool]:
    """
    Return (is_valid, needs_upgrade).

    Accounts created by the first version of this project used an unsalted
    SHA-256 hash. They still log in once, then are silently upgraded.
    """
    if _LEGACY_SHA256.match(stored or ""):
        legacy = hashlib.sha256(password.encode()).hexdigest()
        return hmac.compare_digest(legacy, stored), True
    return check_password_hash(stored, password), False


# --------------------------------------------------------------------------
# Tokens
# --------------------------------------------------------------------------
def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="creditguard-auth")


def issue_token(user_id: int, role: str) -> str:
    return _serializer().dumps({"uid": user_id, "role": role})


def read_token(token: str) -> dict | None:
    try:
        return _serializer().loads(token, max_age=current_app.config["TOKEN_TTL_SECONDS"])
    except (BadSignature, SignatureExpired):
        return None


def _current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    payload = read_token(header[7:].strip())
    if not payload:
        return None
    from database import open_db

    with open_db(current_app.config) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (payload["uid"],)).fetchone()
    if row is None or row["role"] != payload["role"]:
        return None
    return dict(row)


def login_required(*roles: str):
    """Require a valid token, optionally limited to certain roles."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = _current_user()
            if user is None:
                return jsonify(success=False, error="Please log in to continue."), 401
            if roles and user["role"] not in roles:
                return jsonify(success=False, error="You do not have access to this action."), 403
            g.user = user
            return view(*args, **kwargs)

        return wrapped

    return decorator


# --------------------------------------------------------------------------
# Brute-force protection (in memory: fine for one server process)
# --------------------------------------------------------------------------
_failures: dict[str, list[float]] = {}


def _key(identity: str) -> str:
    return f"{request.remote_addr}|{identity.lower()}"


def login_locked(identity: str) -> int:
    """Seconds left on the lock, or 0 if the login may proceed."""
    cfg = current_app.config
    now = time.time()
    window = cfg["LOGIN_LOCK_SECONDS"]
    recent = [t for t in _failures.get(_key(identity), []) if now - t < window]
    _failures[_key(identity)] = recent
    if len(recent) >= cfg["LOGIN_MAX_ATTEMPTS"]:
        return int(window - (now - recent[0])) + 1
    return 0


def record_login_failure(identity: str) -> None:
    _failures.setdefault(_key(identity), []).append(time.time())


def clear_login_failures(identity: str) -> None:
    _failures.pop(_key(identity), None)


def reset_throttle() -> None:  # used by tests
    _failures.clear()
