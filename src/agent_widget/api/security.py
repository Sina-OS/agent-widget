"""Security headers middleware and admin API key gate."""
import hmac
import os

from fastapi import Header, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from agent_widget.config.app_settings import settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        if settings.is_prod:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=63072000; includeSubDomains; preload",
            )
        return response


def require_admin(x_admin_key: str = Header(default="")) -> None:
    esperado = os.getenv("ADMIN_API_KEY", "")
    if not esperado:
        raise HTTPException(status_code=503, detail="Operación no disponible.")
    if not x_admin_key or not hmac.compare_digest(x_admin_key, esperado):
        raise HTTPException(status_code=403, detail="No autorizado.")
