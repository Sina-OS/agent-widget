"""HuggingFace SentenceTransformers embedding provider."""
import logging
from typing import List

from agent_widget.embedder.base import EmbeddingProvider

logger = logging.getLogger(__name__)


class QwenHuggingFaceProvider(EmbeddingProvider):
    def __init__(self, model_name: str = "Qwen/Qwen3-Embedding-8B"):
        logger.info("Loading HuggingFace embedding model %s...", model_name)
        try:
            from sentence_transformers import SentenceTransformer
            import torch

            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self.model = SentenceTransformer(model_name, device=self.device)
            logger.info("Model loaded on %s", self.device.upper())
        except ImportError as exc:
            raise ImportError(
                "Missing dependencies. Run: uv sync --extra huggingface"
            ) from exc

    def generate_embedding(self, text: str) -> List[float]:
        embedding = self.model.encode(
            text, convert_to_numpy=True, normalize_embeddings=True
        )
        return embedding.tolist()

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        embeddings = self.model.encode(
            texts, convert_to_numpy=True, normalize_embeddings=True
        )
        return [e.tolist() for e in embeddings]
