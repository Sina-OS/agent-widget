"""Dedicated small-LLM query classifier with structured JSON output and fail-open."""
from __future__ import annotations

import json
import logging
import re

from agent_widget.config.app_settings import settings
from agent_widget.config.prompt import moderacion_system_prompt

log = logging.getLogger(__name__)

ETIQUETAS = {"relevante", "irrelevante", "inapropiado"}
ETIQUETA_FALLBACK = "relevante"

ETIQUETA_SCHEMA = {
    "type": "object",
    "properties": {"label": {"type": "string", "enum": sorted(ETIQUETAS)}},
    "required": ["label"],
}

_MAX_TURNOS_HISTORIAL = 5
_INTENTOS = 2

_client = None
_pasar_think = True


def _get_client():
    global _client
    if _client is None:
        from ollama import Client

        _client = Client(
            host=settings.moderacion_host or settings.ollama_host,
            timeout=settings.moderacion_timeout_s,
        )
    return _client


def _turnos_usuario(historial: list[dict] | None) -> list[str]:
    turnos = []
    for m in historial or []:
        rol = m.get("rol") or m.get("role")
        contenido = m.get("contenido") or m.get("content")
        if rol == "user" and isinstance(contenido, str) and contenido:
            turnos.append(contenido)
    return turnos[-_MAX_TURNOS_HISTORIAL:]


def _parsear_etiqueta(contenido: str | None) -> str | None:
    if not contenido:
        return None
    try:
        datos = json.loads(contenido)
    except json.JSONDecodeError:
        limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", contenido.strip())
        try:
            datos = json.loads(limpio)
        except json.JSONDecodeError:
            return None
    etiqueta = datos.get("label") if isinstance(datos, dict) else None
    if isinstance(etiqueta, str) and etiqueta.strip().lower() in ETIQUETAS:
        return etiqueta.strip().lower()
    return None


def clasificar(mensaje: str, historial: list[dict] | None) -> tuple[str, str]:
    entrada = json.dumps(
        {"historial_usuario": _turnos_usuario(historial), "mensaje_actual": mensaje},
        ensure_ascii=False,
    )
    messages = [
        {"role": "system", "content": moderacion_system_prompt},
        {"role": "user", "content": entrada},
    ]
    global _pasar_think
    for intento in range(1, _INTENTOS + 1):
        try:
            extra = {"think": False} if _pasar_think else {}
            resp = _get_client().chat(
                model=settings.moderacion_model,
                messages=messages,
                options={"temperature": 0},
                format=ETIQUETA_SCHEMA,
                keep_alive="30m",
                **extra,
            )
            etiqueta = _parsear_etiqueta(getattr(resp.message, "content", None))
            if etiqueta is not None:
                return etiqueta, "llm"
            log.warning(
                "Classifier returned label outside enum (attempt %d/%d).",
                intento,
                _INTENTOS,
            )
        except Exception as e:  # noqa: BLE001
            if _pasar_think and "think" in str(e).lower():
                _pasar_think = False
                log.info("Moderation model does not support `think`; disabling.")
                continue
            log.warning(
                "Moderation classifier failed (attempt %d/%d): %s",
                intento,
                _INTENTOS,
                e,
            )
    log.warning("Classifier failed; failing open to %r.", ETIQUETA_FALLBACK)
    return ETIQUETA_FALLBACK, "fallback"
