"""Structured logging configuration (zero external dependencies)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from flask import g, has_request_context


class JsonFormatter(logging.Formatter):
    """Emit one compact JSON object per log line for log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if has_request_context() and getattr(g, "request_id", None):
            payload["request_id"] = g.request_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(app) -> None:
    level = logging.DEBUG if app.config.get("DEBUG") else logging.INFO
    fmt_mode = str(app.config.get("LOG_FORMAT", "text")).strip().lower()
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler()
    if fmt_mode == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.handlers = [handler]
