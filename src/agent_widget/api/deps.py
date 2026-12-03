"""Shared FastAPI dependencies for optional session and CSRF validation."""
import hmac

from fastapi import Depends, HTTPException, Request

from agent_widget.api.session import CSRF_HEADER, SESSION_COOKIE, leer_sesion


def sesion_actual(request: Request) -> dict | None:
    return leer_sesion(request.cookies.get(SESSION_COOKIE))


def require_session(sesion: dict | None = Depends(sesion_actual)) -> dict:
    if sesion is None:
        raise HTTPException(status_code=401, detail="Sesión requerida.")
    return sesion


def require_csrf(
    request: Request, sesion: dict = Depends(require_session)
) -> dict:
    enviado = request.headers.get(CSRF_HEADER)
    esperado = sesion.get("csrf")
    if not enviado or not esperado or not hmac.compare_digest(enviado, esperado):
        raise HTTPException(status_code=403, detail="Token CSRF inválido.")
    return sesion


def require_csrf_si_sesion(
    request: Request, sesion: dict | None = Depends(sesion_actual)
) -> dict | None:
    if sesion is None:
        return None
    enviado = request.headers.get(CSRF_HEADER)
    esperado = sesion.get("csrf")
    if not enviado or not esperado or not hmac.compare_digest(enviado, esperado):
        raise HTTPException(status_code=403, detail="Token CSRF inválido.")
    return sesion
