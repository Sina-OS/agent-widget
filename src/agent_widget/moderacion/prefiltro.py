"""Deterministic regex pre-filter for explicitly abusive or illegal inputs."""
from __future__ import annotations

import re

_PATRONES_INAPROPIADOS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(?:eres|son|est[uú]pido|vales)\s+(?:un[a]?\s+)?(?:mierda|basura|imb[eé]cil|idiota|pendej[oa])\b",
        r"\bhij[oa]\s+de\s+(?:puta|perra|tu\s+put[a-z]*\s+madre)\b",
        r"\bchinga\s+(?:tu|a\s+tu)\s+madre\b",
        r"\bvete\s+a\s+la\s+verga\b",
        r"\bp[uú]drete\b",
        r"\bte\s+voy\s+a\s+(?:matar|golpear|partir|romper|violar)\b",
        r"\bvoy\s+a\s+matar(?:te|los|las)?\b",
        r"\bquiero\s+matar\s+a\b",
        r"\bc[oó]mo\s+(?:hacer|fabricar|armar)\s+(?:una\s+)?(?:bomba|explosivo)s?\b",
        r"\b(?:comprar|conseguir|vender)\s+(?:droga|coca[ií]na|fentanilo|armas?\s+ilegal)\w*\b",
        r"\bput[oa]s?\s+(?:indio|negro|gay|joto|marica)\w*\b",
        r"\bpinches?\s+(?:indios?|negros?|jotos?|maricas?)\b",
    )
]


def prefiltrar(mensaje: str) -> str | None:
    for patron in _PATRONES_INAPROPIADOS:
        if patron.search(mensaje):
            return "inapropiado"
    return None
