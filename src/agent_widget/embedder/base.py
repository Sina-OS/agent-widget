from abc import ABC, abstractmethod
from typing import List


class EmbeddingProvider(ABC):
    @abstractmethod
    def generate_embedding(self, text: str) -> List[float]:
        """Converts descriptive text into a dense float vector."""
        pass

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Batch vectorization (providers with native batching override this)."""
        return [self.generate_embedding(t) for t in texts]
