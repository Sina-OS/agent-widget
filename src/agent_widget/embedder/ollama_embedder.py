"""Embedding provider via Ollama (/api/embed)."""
from __future__ import annotations

import logging
from typing import List

from agent_widget.embedder.base import EmbeddingProvider

log = logging.getLogger(__name__)


class OllamaEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self, model_name: str = "qwen3-embedding:8b", host: str | None = None
    ):
        from ollama import Client

        from agent_widget.config.app_settings import settings

        self.model_name = model_name
        self.client = Client(host=host or settings.ollama_host)

    def generate_embedding(self, text: str) -> List[float]:
        return self.generate_embeddings([text])[0]

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        respuesta = self.client.embed(model=self.model_name, input=texts)
        return [list(v) for v in respuesta["embeddings"]]
