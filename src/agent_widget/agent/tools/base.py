"""Tool definitions, per-request context closure, and TOON serialization."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from agent_widget.agent.llm.base import ToolCall

log = logging.getLogger(__name__)


@dataclass
class ContextoConsulta:
    """Per-request tenant/store context injected into tools (never exposed to LLM prompt spoofing)."""
    tienda: str | None = None
    sucursal: str | None = None


@dataclass
class Tool:
    nombre: str
    descripcion: str
    parametros: dict[str, Any]
    fn: Callable[..., Any]

    def a_esquema_ollama(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.nombre,
                "description": self.descripcion,
                "parameters": {
                    "type": "object",
                    "properties": self.parametros.get("properties", {}),
                    "required": self.parametros.get("required", []),
                },
            },
        }


@dataclass
class RegistroTools:
    tools: dict[str, Tool] = field(default_factory=dict)

    def registrar(self, tool: Tool) -> None:
        self.tools[tool.nombre] = tool

    def esquemas(self) -> list[dict[str, Any]]:
        return [t.a_esquema_ollama() for t in self.tools.values()]

    def ejecutar(self, llamada: ToolCall) -> str:
        tool = self.tools.get(llamada.nombre)
        if tool is None:
            return _serializar({"error": f"tool desconocida: {llamada.nombre}"})
        try:
            resultado = tool.fn(**(llamada.argumentos or {}))
        except TypeError as e:
            return _serializar({"error": f"argumentos inválidos: {e}"})
        except Exception as e:  # noqa: BLE001
            log.exception("Error executing tool %s", llamada.nombre)
            return _serializar({"error": f"fallo en {llamada.nombre}: {e}"})
        return _serializar(resultado)


def _serializar(resultado: Any) -> str:
    """Serializes tool output in compact TOON format (~40% fewer tokens than JSON)."""
    try:
        from toon import encode

        plano = json.loads(json.dumps(resultado, ensure_ascii=False, default=str))
        return encode(plano)
    except Exception:  # noqa: BLE001
        return json.dumps(resultado, ensure_ascii=False, default=str)
