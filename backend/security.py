"""Password hashing, signed login tokens, access decorators and login throttling."""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import hmac
import re
import threading
import time
from functools import wraps
from pathlib import Path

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


def issue_token(user_id: int, role: str, token_version: int = 1) -> str:
    return _serializer().dumps({"uid": user_id, "role": role, "tv": int(token_version)})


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
    current_tv = int(row["token_version"] if "token_version" in row.keys() and row["token_version"] is not None else 1)
    if int(payload.get("tv", 1)) != current_tv:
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
# Brute-force protection (bounded LRU in memory; use Redis for multi-worker prod)
# --------------------------------------------------------------------------
_failures: OrderedDict[str, list[float]] = OrderedDict()
_failures_lock = threading.Lock()


def _key(identity: str) -> str:
    return f"{request.remote_addr}|{identity.lower()}"


def _prune_failures(now: float, window: float, max_keys: int) -> None:
    expired = [k for k, times in _failures.items() if not times or now - times[-1] >= window]
    for k in expired:
        _failures.pop(k, None)
    while len(_failures) > max_keys:
        _failures.popitem(last=False)


def login_locked(identity: str) -> int:
    """Seconds left on the lock, or 0 if the login may proceed."""
    cfg = current_app.config
    now = time.time()
    window = cfg["LOGIN_LOCK_SECONDS"]
    max_keys = int(cfg.get("LOGIN_MAX_TRACKED_KEYS", 10_000))
    key = _key(identity)
    with _failures_lock:
        _prune_failures(now, window, max_keys)
        recent = [t for t in _failures.get(key, []) if now - t < window]
        if recent:
            _failures[key] = recent
            _failures.move_to_end(key)
        else:
            _failures.pop(key, None)
        if len(recent) >= cfg["LOGIN_MAX_ATTEMPTS"]:
            return int(window - (now - recent[0])) + 1
    return 0


def record_login_failure(identity: str) -> None:
    cfg = current_app.config
    now = time.time()
    window = cfg["LOGIN_LOCK_SECONDS"]
    max_keys = int(cfg.get("LOGIN_MAX_TRACKED_KEYS", 10_000))
    key = _key(identity)
    with _failures_lock:
        recent = [t for t in _failures.get(key, []) if now - t < window]
        recent.append(now)
        _failures[key] = recent
        _failures.move_to_end(key)
        _prune_failures(now, window, max_keys)


def clear_login_failures(identity: str) -> None:
    with _failures_lock:
        _failures.pop(_key(identity), None)


def reset_throttle() -> None:  # used by tests
    with _failures_lock:
        _failures.clear()


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in streaming chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
