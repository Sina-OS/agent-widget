"""Stateless HMAC-signed session cookies + CSRF double-submit verification."""
import secrets

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from agent_widget.config.app_settings import SESSION_SECRET, settings

SESSION_COOKIE = "widget_session"
CSRF_COOKIE = "widget_csrf"
CSRF_HEADER = "x-csrf-token"
_SALT = "agent_widget.session.v1"

_serializer = URLSafeTimedSerializer(SESSION_SECRET, salt=_SALT)


def nuevo_csrf() -> str:
    return secrets.token_urlsafe(32)


def firmar_sesion(sub: str, csrf: str) -> str:
    return _serializer.dumps({"sub": sub, "csrf": csrf})


def leer_sesion(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=settings.session_ttl_seconds)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict) or "sub" not in data:
        return None
    return data
