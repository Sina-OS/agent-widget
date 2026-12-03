"""
SSE streaming chat endpoint (`POST /api/v1/chat`) + conversation history CRUD.
Works statelessly for anonymous widget embeds, or persists conversations to MongoDB
when a session is active.
"""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from slowapi.util import get_remote_address

from agent_widget.agent.agent import responder_stream
from agent_widget.agent.llm.factory import get_llm_provider
from agent_widget.agent.tools.base import ContextoConsulta
from agent_widget.api.deps import (
    require_csrf,
    require_csrf_si_sesion,
    require_session,
    sesion_actual,
)
from agent_widget.api.ratelimit import limiter
from agent_widget.config.app_settings import settings
from agent_widget.db.chat_store import ChatStore, ConversacionesLlenas
from agent_widget.moderacion.moderar import ResultadoModeracion, moderar

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class ContextoIn(BaseModel):
    tienda: str | None = Field(default=None, max_length=100)
    sucursal: str | None = Field(default=None, max_length=100)


_MAX_MENSAJE = 4000
_MAX_HISTORIAL = 50
_MAX_CONTENIDO_HISTORIAL = 8000


class ChatIn(BaseModel):
    mensaje: str = Field(min_length=1, max_length=_MAX_MENSAJE)
    conversacion_id: str | None = None
    historial: list[dict] | None = Field(default=None, max_length=_MAX_HISTORIAL)
    contexto: ContextoIn | None = None

    @field_validator("historial")
    @classmethod
    def _validar_historial(cls, v: list[dict] | None) -> list[dict] | None:
        if v is None:
            return v
        for item in v:
            contenido = item.get("contenido") or item.get("content") or ""
            if isinstance(contenido, str) and len(contenido) > _MAX_CONTENIDO_HISTORIAL:
                raise ValueError(
                    f"History message content exceeds {_MAX_CONTENIDO_HISTORIAL} characters."
                )
        return v


class TituloIn(BaseModel):
    titulo: str | None = "Nueva conversación"


def _sse(evento: str, dato) -> str:
    return f"event: {evento}\ndata: {json.dumps(dato, ensure_ascii=False, default=str)}\n\n"


def _respuesta_moderada(
    veredicto: ResultadoModeracion, body: ChatIn, sesion: dict | None
) -> StreamingResponse:
    dato = {
        "respuesta": veredicto.respuesta,
        "metadatos": {
            "moderacion": {
                "etiqueta": veredicto.etiqueta,
                "origen": veredicto.origen,
                "accion": veredicto.accion,
            }
        },
    }
    if veredicto.etiqueta == "irrelevante" and sesion is not None and body.conversacion_id:
        store = ChatStore()
        if store.disponible:
            store.append_mensajes(
                sesion["sub"],
                body.conversacion_id,
                [
                    {"rol": "user", "contenido": body.mensaje},
                    {
                        "rol": "assistant",
                        "contenido": veredicto.respuesta,
                        "metadatos": dato["metadatos"],
                    },
                ],
            )
            dato["conversacion_id"] = body.conversacion_id

    def stream():
        yield _sse("done", dato)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _guard_chat():
    if not settings.enable_chat:
        raise HTTPException(status_code=503, detail="Assistant is disabled.")
    provider = get_llm_provider()
    if provider is None:
        raise HTTPException(
            status_code=503, detail="Assistant LLM provider is currently unavailable."
        )
    return provider


@router.post("")
@limiter.limit("20/minute")
def chat(
    request: Request,
    body: ChatIn,
    sesion: dict | None = Depends(sesion_actual),
    _csrf=Depends(require_csrf_si_sesion),
):
    provider = _guard_chat()

    if settings.enable_moderacion:
        identidad = (
            f"user:{sesion['sub']}" if sesion else f"ip:{get_remote_address(request)}"
        )
        veredicto = moderar(body.mensaje, body.historial, identidad)
        if not veredicto.permitido:
            return _respuesta_moderada(veredicto, body, sesion)

    c = body.contexto or ContextoIn()
    ctx = ContextoConsulta(tienda=c.tienda, sucursal=c.sucursal)

    store = ChatStore() if sesion is not None else None
    conv_id = body.conversacion_id
    conv_autocreada = False
    if store is not None and store.disponible and not conv_id:
        try:
            conv_id = store.crear_conversacion(sesion["sub"])["id"]
            conv_autocreada = True
        except ConversacionesLlenas:
            conv_id = None

    def stream():
        done = None
        persistido = False
        try:
            for ev in responder_stream(body.mensaje, ctx, body.historial, provider):
                if ev.tipo == "done":
                    done = ev.dato
                    if conv_id:
                        done["conversacion_id"] = conv_id
                yield _sse(ev.tipo, ev.dato)
            if done and store is not None and store.disponible and conv_id:
                store.append_mensajes(
                    sesion["sub"],
                    conv_id,
                    [
                        {"rol": "user", "contenido": body.mensaje},
                        {
                            "rol": "assistant",
                            "contenido": done["respuesta"],
                            "metadatos": done.get("metadatos"),
                        },
                    ],
                )
                persistido = True
        finally:
            if conv_autocreada and not persistido and store is not None and conv_id:
                store.borrar_conversacion(sesion["sub"], conv_id)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversaciones")
def listar_conversaciones(sesion: dict = Depends(require_session)):
    return {"conversaciones": ChatStore().listar_conversaciones(sesion["sub"])}


@router.post("/conversaciones")
def crear_conversacion(body: TituloIn, sesion: dict = Depends(require_csrf)):
    store = ChatStore()
    if not store.disponible:
        raise HTTPException(status_code=503, detail="Chat history unavailable.")
    try:
        conv = store.crear_conversacion(
            sesion["sub"], body.titulo or "Nueva conversación"
        )
    except ConversacionesLlenas as e:
        raise HTTPException(status_code=409, detail=str(e))
    return conv


@router.delete("/conversaciones/{conversacion_id}")
def borrar_conversacion(conversacion_id: str, sesion: dict = Depends(require_csrf)):
    ok = ChatStore().borrar_conversacion(sesion["sub"], conversacion_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"ok": True}


@router.get("/conversaciones/{conversacion_id}/mensajes")
def cargar_mensajes(
    conversacion_id: str,
    chunk: str | None = None,
    sesion: dict = Depends(require_session),
):
    chunk_data = ChatStore().cargar_chunk(sesion["sub"], conversacion_id, chunk)
    if chunk_data is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return chunk_data
