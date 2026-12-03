import logging
import os
from typing import Any, Dict, List, Optional

from agent_widget.embedder.base import EmbeddingProvider

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_PROVIDER = "ollama"
DEFAULT_MODELS = {
    "ollama": "qwen3-embedding:8b",
    "huggingface": "Qwen/Qwen3-Embedding-8B",
}


class EmbeddingService:
    def __init__(self, provider: EmbeddingProvider):
        self.provider = provider

    def _texto_producto(self, producto: str, tienda: str, precio: float) -> str:
        return (
            f"Producto: {producto}. Comercio: {tienda}. "
            f"Precio: ${precio:.2f}."
        )

    def vectorizar_supermercado(
        self, producto: str, tienda: str, precio: float
    ) -> List[float]:
        return self.provider.generate_embedding(
            self._texto_producto(producto, tienda, precio)
        )

    def vectorizar_productos(self, productos: List[Dict[str, Any]]) -> List[List[float]]:
        textos = [
            self._texto_producto(
                p.get("producto", ""), p.get("tienda", ""), float(p.get("precio", 0.0))
            )
            for p in productos
        ]
        return self.provider.generate_embeddings(textos)

    def vectorizar_consulta(self, texto: str) -> List[float]:
        return self.provider.generate_embedding(texto)


_service: Optional[EmbeddingService] = None
_service_intentado = False


def _embeddings_habilitado() -> bool:
    return os.getenv("ENABLE_EMBEDDINGS", "0").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def get_embedding_service() -> Optional[EmbeddingService]:
    global _service, _service_intentado

    if not _embeddings_habilitado():
        return None

    if _service_intentado:
        return _service

    _service_intentado = True
    try:
        proveedor = (
            os.getenv("EMBEDDING_PROVIDER", DEFAULT_EMBEDDING_PROVIDER).strip().lower()
        )
        model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_MODELS.get(proveedor, ""))
        logger.info(
            "Initializing embeddings: provider='%s', model='%s'...",
            proveedor,
            model_name,
        )
        _service = EmbeddingService(_construir_provider(proveedor, model_name))
    except Exception as e:
        logger.error("Failed to initialize embedding service: %s", e)
        _service = None
    return _service


def _construir_provider(proveedor: str, model_name: str) -> EmbeddingProvider:
    if proveedor == "ollama":
        from agent_widget.embedder.ollama_embedder import OllamaEmbeddingProvider

        return OllamaEmbeddingProvider(model_name=model_name)
    if proveedor == "huggingface":
        from agent_widget.embedder.qwen_embedder import QwenHuggingFaceProvider

        return QwenHuggingFaceProvider(model_name=model_name)
    raise ValueError(
        f"Unknown EMBEDDING_PROVIDER: '{proveedor}' (use 'ollama' or 'huggingface')"
    )
