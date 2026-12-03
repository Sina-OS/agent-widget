"""Lazy VLM provider factory gated by ENABLE_VLM and VLM_PROVIDER."""
from __future__ import annotations

import logging

from agent_widget.config.app_settings import settings
from agent_widget.config.credentials import ollama_api_key
from agent_widget.vlm.base import VLMProvider

log = logging.getLogger(__name__)

_provider: VLMProvider | None = None
_intentado: bool = False


def get_vlm_provider() -> VLMProvider | None:
    global _provider, _intentado

    if not settings.enable_vlm:
        return None
    if _intentado:
        return _provider

    _intentado = True
    proveedor = settings.vlm_provider.strip().lower()
    try:
        if proveedor == "ollama":
            from agent_widget.vlm.ollama_vlm import OllamaVLMProvider

            _provider = OllamaVLMProvider(
                modelo=settings.vlm_model,
                host=settings.vlm_host,
                api_key=ollama_api_key,
            )
        else:
            log.error("Unknown VLM_PROVIDER: %r", proveedor)
            _provider = None
    except Exception as e:  # noqa: BLE001
        log.error("Failed to initialize VLM provider (%s): %s", proveedor, e)
        _provider = None

    return _provider
