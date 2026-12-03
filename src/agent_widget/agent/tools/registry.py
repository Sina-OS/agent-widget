"""Assembles the per-request tool registry bound to the tenant/query context."""
from __future__ import annotations

from typing import Any

from agent_widget.agent.tools import supermercado_tools
from agent_widget.agent.tools.base import ContextoConsulta, RegistroTools, Tool
from agent_widget.db.repository import SupermercadoRepository


def _tools_datos(ctx: ContextoConsulta) -> list[Tool]:
    def datos_disponibles() -> dict[str, Any]:
        return {
            "catalogo": SupermercadoRepository().estado_cache(),
        }

    return [
        Tool(
            nombre="datos_disponibles",
            descripcion="Indica la fecha de última actualización del catálogo de productos.",
            parametros={"properties": {}, "required": []},
            fn=datos_disponibles,
        )
    ]


def construir_registro(contexto: ContextoConsulta) -> RegistroTools:
    registro = RegistroTools()
    for tool in supermercado_tools._tools(contexto):
        registro.registrar(tool)
    for tool in _tools_datos(contexto):
        registro.registrar(tool)
    return registro
