"""
Progressive ban persistence and moderation audit log over MongoDB.
Degrades gracefully to stateless warnings if MongoDB is offline.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from agent_widget.db.mongo import (
    COL_MODERACION_LOG,
    COL_MODERACION_USUARIOS,
    get_mongo_db,
)
from agent_widget.moderacion.baneo import (
    ahora_utc,
    calcular_sancion,
    mensaje_sancion,
    mensaje_tiempo_restante,
)

log = logging.getLogger(__name__)


def _como_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class ModeracionStore:
    def __init__(self) -> None:
        self.db = get_mongo_db()

    @property
    def disponible(self) -> bool:
        return self.db is not None

    def revisar_baneo(self, identidad: str) -> str | None:
        if not self.disponible:
            return None
        try:
            doc = self.db[COL_MODERACION_USUARIOS].find_one({"identidad": identidad})
            if not doc or not doc.get("banned_until"):
                return None
            ahora = ahora_utc()
            banned_until = _como_utc(doc["banned_until"])
            if banned_until > ahora:
                return mensaje_tiempo_restante(banned_until, ahora)
            self.db[COL_MODERACION_USUARIOS].update_one(
                {"identidad": identidad}, {"$unset": {"banned_until": ""}}
            )
            return None
        except Exception:  # noqa: BLE001
            log.exception("Failed to check ban status for %s", identidad)
            return None

    def registrar_inapropiado(self, identidad: str) -> tuple[str, str]:
        ahora = ahora_utc()
        if not self.disponible:
            log.warning("Mongo unavailable; strike for %s not persisted.", identidad)
            return mensaje_sancion(None), "advertencia_sin_persistir"
        try:
            col = self.db[COL_MODERACION_USUARIOS]
            col.update_one(
                {
                    "identidad": identidad,
                    "last_inappropriate": {"$lt": ahora - timedelta(hours=1)},
                    "$or": [
                        {"sancion_previa_s": {"$exists": False}},
                        {"sancion_previa_s": None},
                        {"sancion_previa_s": {"$lt": 3600}},
                    ],
                },
                {"$set": {"inappropriate_tries": 0}},
            )
            from pymongo import ReturnDocument

            doc = col.find_one_and_update(
                {"identidad": identidad},
                {
                    "$inc": {"inappropriate_tries": 1},
                    "$set": {"last_inappropriate": ahora, "actualizado_en": ahora},
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            tries = int(doc["inappropriate_tries"])
            sancion = calcular_sancion(tries)
            if sancion is None:
                col.update_one(
                    {"identidad": identidad}, {"$set": {"sancion_previa_s": None}}
                )
                return mensaje_sancion(None), "advertencia"
            col.update_one(
                {"identidad": identidad},
                {
                    "$set": {
                        "banned_until": ahora + sancion,
                        "sancion_previa_s": sancion.total_seconds(),
                    }
                },
            )
            return mensaje_sancion(sancion), f"baneo_{int(sancion.total_seconds())}s"
        except Exception:  # noqa: BLE001
            log.exception("Failed to record moderation strike for %s", identidad)
            return mensaje_sancion(None), "advertencia_sin_persistir"

    def auditar(
        self,
        identidad: str,
        mensaje: str,
        etiqueta: str,
        origen: str,
        accion: str,
        duracion_ms: float | None = None,
    ) -> None:
        if not self.disponible:
            return
        try:
            self.db[COL_MODERACION_LOG].insert_one(
                {
                    "identidad": identidad,
                    "mensaje": mensaje[:500],
                    "etiqueta": etiqueta,
                    "origen": origen,
                    "accion": accion,
                    "duracion_ms": round(duracion_ms, 1) if duracion_ms is not None else None,
                    "creado_en": ahora_utc(),
                }
            )
        except Exception:  # noqa: BLE001
            log.exception("Failed to write moderation audit log")
