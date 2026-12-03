"""Moderation router: active ban -> regex pre-filter -> classifier -> decision."""
from __future__ import annotations

import time
from dataclasses import dataclass

from agent_widget.db.stores import ModeracionStore
from agent_widget.moderacion.clasificador import clasificar
from agent_widget.moderacion.prefiltro import prefiltrar
from agent_widget.moderacion.textos import TEXTO_IRRELEVANTE, TEXTO_NO_ENTENDI


@dataclass
class ResultadoModeracion:
    permitido: bool
    etiqueta: str
    origen: str
    accion: str
    respuesta: str | None = None


def moderar(
    mensaje: str,
    historial: list[dict] | None,
    identidad: str,
    store: ModeracionStore | None = None,
    clasificar_fn=None,
) -> ResultadoModeracion:
    inicio = time.time()
    store = store if store is not None else ModeracionStore()
    clasificar_fn = clasificar_fn or clasificar

    msg_baneo = store.revisar_baneo(identidad)
    if msg_baneo is not None:
        resultado = ResultadoModeracion(
            permitido=False,
            etiqueta="baneado",
            origen="baneo",
            accion="bloqueado_por_baneo",
            respuesta=msg_baneo,
        )
        store.auditar(
            identidad,
            mensaje,
            resultado.etiqueta,
            resultado.origen,
            resultado.accion,
            (time.time() - inicio) * 1000.0,
        )
        return resultado

    etiqueta = prefiltrar(mensaje)
    if etiqueta is not None:
        origen = "prefiltro"
    else:
        etiqueta, origen = clasificar_fn(mensaje, historial)

    if etiqueta == "relevante":
        resultado = ResultadoModeracion(
            permitido=True, etiqueta=etiqueta, origen=origen, accion="paso"
        )
    elif etiqueta == "irrelevante":
        resultado = ResultadoModeracion(
            permitido=False,
            etiqueta=etiqueta,
            origen=origen,
            accion="rechazo_irrelevante",
            respuesta=TEXTO_IRRELEVANTE,
        )
    elif etiqueta == "inapropiado":
        respuesta, accion = store.registrar_inapropiado(identidad)
        resultado = ResultadoModeracion(
            permitido=False,
            etiqueta=etiqueta,
            origen=origen,
            accion=accion,
            respuesta=respuesta,
        )
    else:
        resultado = ResultadoModeracion(
            permitido=False,
            etiqueta=etiqueta,
            origen=origen,
            accion="etiqueta_desconocida",
            respuesta=TEXTO_NO_ENTENDI,
        )

    store.auditar(
        identidad,
        mensaje,
        resultado.etiqueta,
        resultado.origen,
        resultado.accion,
        (time.time() - inicio) * 1000.0,
    )
    return resultado
