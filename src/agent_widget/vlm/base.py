"""Abstract Vision-Language Model provider contract."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class VLMUso:
    modelo: str
    input_tokens: int = 0
    output_tokens: int = 0
    duracion_ms: float = 0.0


@dataclass
class VLMResultado:
    datos: dict
    uso: VLMUso | None = None


class VLMProvider(ABC):
    @abstractmethod
    def extraer(
        self,
        imagen_path: str,
        prompt: str,
        formato: dict | None = None,
    ) -> VLMResultado:
        ...
