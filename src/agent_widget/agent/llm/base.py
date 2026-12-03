"""Abstract LLM provider contract with streaming deltas, tool calls, and telemetry."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class ToolCall:
    id: str
    nombre: str
    argumentos: dict[str, Any]


@dataclass
class LLMUso:
    modelo: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int | None = None
    duracion_ms: float = 0.0
    tokens_por_segundo: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "modelo": self.modelo,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cached_tokens": self.cached_tokens,
            "duracion_ms": round(self.duracion_ms, 1),
            "tokens_por_segundo": (
                round(self.tokens_por_segundo, 1)
                if self.tokens_por_segundo is not None
                else None
            ),
        }


@dataclass
class LLMDelta:
    texto: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    uso: LLMUso | None = None
    fin: bool = False


class LLMProvider(ABC):
    @abstractmethod
    def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Iterator[LLMDelta]:
        raise NotImplementedError

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> tuple[str, list[ToolCall], LLMUso]:
        texto = ""
        tool_calls: list[ToolCall] = []
        uso: LLMUso | None = None
        for delta in self.chat_stream(messages, tools):
            texto += delta.texto
            if delta.tool_calls:
                tool_calls.extend(delta.tool_calls)
            if delta.uso is not None:
                uso = delta.uso
        return texto, tool_calls, uso or LLMUso(modelo="desconocido")
