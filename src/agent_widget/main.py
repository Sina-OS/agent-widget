"""
FastAPI entrypoint for Agent-Widget (Sina-OS).
Exposes SSE chat streaming, catalog search, and health telemetry for B2B embeds.
"""
from contextlib import asynccontextmanager
import logging
import time
from typing import cast

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from agent_widget.api.chat import router as chat_router
from agent_widget.api.ratelimit import limiter
from agent_widget.api.security import SecurityHeadersMiddleware
from agent_widget.config.app_settings import settings
from agent_widget.config.credentials import DB_URL
from agent_widget.config.logging_config import configurar_logging
from agent_widget.db.repository import SupermercadoRepository

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configurar_logging()
    yield


app = FastAPI(
    title="Agent-Widget API",
    description="White-label B2B Agent-as-a-Service backend engine (Sina-OS).",
    version="0.1.0",
    lifespan=lifespan,
)


def _rate_limit_handler(request: Request, exc: Exception) -> Response:
    return _rate_limit_exceeded_handler(request, cast(RateLimitExceeded, exc))


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Widget-Key"],
    )

app.include_router(chat_router)

_HEALTH_TTL = 60
_health_cache: tuple[float, dict] | None = None


@app.get("/api/v1/health")
def health(response: Response):
    global _health_cache
    ahora = time.monotonic()
    if _health_cache is None or ahora - _health_cache[0] > _HEALTH_TTL:
        _health_cache = (
            ahora,
            {
                "status": "ok",
                "chat_enabled": settings.enable_chat,
                "llm_provider": settings.llm_provider,
                "catalogo": SupermercadoRepository(db_url=DB_URL).estado_cache(),
            },
        )
    response.headers["Cache-Control"] = "public, max-age=60"
    return _health_cache[1]


@app.get("/api/v1/products")
def search_products(
    q: str | None = None,
    tienda: str | None = None,
    departamento: str | None = None,
    categoria: str | None = None,
    limit: int = 30,
):
    """Catalog search endpoint (pgvector semantic search with ILIKE fallback)."""
    try:
        repo = SupermercadoRepository(db_url=DB_URL)
        datos = repo.buscar(
            q=q,
            tienda=tienda,
            departamento=departamento,
            categoria=categoria,
            limit=limit,
        )
        return {
            "status": "ok",
            "q": q,
            "total": len(datos),
            "datos": datos,
        }
    except Exception:
        log.exception("Error searching product catalog")
        raise HTTPException(status_code=500, detail="Internal server error.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
