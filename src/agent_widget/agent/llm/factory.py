"""Lazy LLM provider factory gated by ENABLE_CHAT and LLM_PROVIDER."""
from __future__ import annotations

import logging

from agent_widget.agent.llm.base import LLMProvider
from agent_widget.config.app_settings import settings
from agent_widget.config.credentials import ollama_api_key

log = logging.getLogger(__name__)

_provider: LLMProvider | None = None
_intentado: bool = False


def get_llm_provider() -> LLMProvider | None:
    global _provider, _intentado

    if not settings.enable_chat:
        return None
    if _intentado:
        return _provider

    _intentado = True
    proveedor = settings.llm_provider.strip().lower()
    try:
        if proveedor == "ollama":
            from agent_widget.agent.llm.ollama_provider import OllamaProvider

            _provider = OllamaProvider(
                modelo=settings.ollama_model,
                host=settings.ollama_host,
                temperatura=settings.llm_temperature,
                api_key=ollama_api_key,
            )
        else:
            log.error("Unknown LLM_PROVIDER: %r", proveedor)
            _provider = None
    except Exception as e:  # noqa: BLE001
        log.error("Failed to initialize LLM provider (%s): %s", proveedor, e)
        _provider = None

    return _provider
