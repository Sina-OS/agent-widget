"""
Minimal state-graph engine (LangGraph-style without heavy external dependencies).
Nodes may be plain functions or generators yielding live streaming events.
"""
from __future__ import annotations

import inspect
from typing import Any, Callable, Iterator

END = "__end__"

Nodo = Callable[[dict], Any]
Router = Callable[[dict], str]


class Grafo:
    def __init__(self) -> None:
        self._nodos: dict[str, Nodo] = {}
        self._aristas: dict[str, str] = {}
        self._condicionales: dict[str, tuple[Router, dict[str, str]]] = {}
        self._entrada: str | None = None

    def add_node(self, nombre: str, fn: Nodo) -> None:
        self._nodos[nombre] = fn

    def set_entry(self, nombre: str) -> None:
        self._entrada = nombre

    def add_edge(self, origen: str, destino: str) -> None:
        self._aristas[origen] = destino

    def add_conditional_edges(
        self, origen: str, router: Router, mapping: dict[str, str]
    ) -> None:
        self._condicionales[origen] = (router, mapping)

    def _siguiente(self, actual: str, state: dict) -> str:
        if actual in self._condicionales:
            router, mapping = self._condicionales[actual]
            clave = router(state)
            return mapping.get(clave, END)
        return self._aristas.get(actual, END)

    def stream(self, state: dict) -> Iterator[Any]:
        if self._entrada is None:
            raise RuntimeError("Graph has no entry node (set_entry).")

        actual = self._entrada
        while actual != END:
            fn = self._nodos[actual]
            resultado = fn(state)
            if inspect.isgenerator(resultado):
                actualizacion = yield from resultado
            else:
                actualizacion = resultado
            if actualizacion:
                state.update(actualizacion)
            actual = self._siguiente(actual, state)
