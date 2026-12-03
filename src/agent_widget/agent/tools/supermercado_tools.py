"""Catalog tools: semantic/text product search and shopping list comparison."""
from __future__ import annotations

from typing import Any

from agent_widget.agent.tools.base import ContextoConsulta, Tool
from agent_widget.db.repository import SupermercadoRepository


def _tools(ctx: ContextoConsulta) -> list[Tool]:
    repo = SupermercadoRepository()

    def buscar_producto(
        producto: str,
        tienda: str | None = None,
        categoria: str | None = None,
        top_n: int = 5,
    ) -> dict[str, Any]:
        if not producto or not producto.strip():
            return {"error": "falta el nombre del producto."}
        top_n = max(1, min(int(top_n), 20))
        tienda_filtro = ctx.tienda or tienda
        filas = repo.buscar(
            q=producto.strip(),
            tienda=tienda_filtro,
            categoria=categoria,
            limit=top_n,
        )
        return {
            "producto_buscado": producto,
            "total": len(filas),
            "resultados": [
                {
                    "producto": f["producto"],
                    "precio": f["precio"],
                    "tienda": f["tienda"],
                    "categoria": f.get("categoria"),
                    "marca": f.get("marca"),
                    "unidad": f.get("unidad"),
                }
                for f in filas
            ],
        }

    def comparar_lista(items: list[str]) -> dict[str, Any]:
        if not items:
            return {"error": "la lista de items está vacía."}
        detalle = []
        total_mejor = 0.0
        for item in items:
            filas = repo.buscar(q=str(item).strip(), tienda=ctx.tienda, limit=5)
            if not filas:
                detalle.append({"item": item, "encontrado": False})
                continue
            mejor = min(filas, key=lambda f: f["precio"])
            total_mejor += mejor["precio"]
            detalle.append(
                {
                    "item": item,
                    "encontrado": True,
                    "mas_barato": {
                        "producto": mejor["producto"],
                        "precio": mejor["precio"],
                        "tienda": mejor["tienda"],
                    },
                }
            )
        return {
            "items": detalle,
            "total_estimado_mas_barato": round(total_mejor, 2),
            "encontrados": sum(1 for d in detalle if d.get("encontrado")),
            "solicitados": len(items),
        }

    return [
        Tool(
            nombre="buscar_producto",
            descripcion=(
                "Busca productos en el catálogo por nombre (búsqueda semántica pgvector o texto) "
                "y devuelve las opciones más económicas. Permite filtrar por tienda o categoría."
            ),
            parametros={
                "properties": {
                    "producto": {
                        "type": "string",
                        "description": "Nombre o descripción del producto, p. ej. 'leche deslactosada', 'aceite'.",
                    },
                    "tienda": {
                        "type": "string",
                        "description": "Filtrar por nombre de tienda o sucursal (opcional).",
                    },
                    "categoria": {
                        "type": "string",
                        "description": "Filtrar por categoría (opcional).",
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Cantidad de resultados (1-20).",
                    },
                },
                "required": ["producto"],
            },
            fn=buscar_producto,
        ),
        Tool(
            nombre="comparar_lista",
            descripcion=(
                "Dada una lista de varios productos, encuentra la opción más económica de cada uno "
                "en el catálogo y calcula el total estimado."
            ),
            parametros={
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Lista de productos a cotizar.",
                    },
                },
                "required": ["items"],
            },
            fn=comparar_lista,
        ),
    ]
