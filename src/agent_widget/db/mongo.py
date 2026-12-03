"""
Lazy MongoDB client for conversation history and moderation state.
Degrades gracefully to `None` when MongoDB is unavailable (stateless mode).
"""
from __future__ import annotations

import logging

from agent_widget.config.app_settings import settings

log = logging.getLogger(__name__)

_db = None
_intentado = False

COL_CONVERSACIONES = "conversaciones"
COL_CHUNKS = "chat_chunks"
COL_MODERACION_USUARIOS = "moderacion_usuarios"
COL_MODERACION_LOG = "moderacion_log"


def get_mongo_db():
    """Returns the MongoDB Database instance, or None if unavailable."""
    global _db, _intentado
    if _intentado:
        return _db
    _intentado = True
    try:
        from pymongo import ASCENDING, DESCENDING, MongoClient

        client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=1500)
        client.admin.command("ping")
        db = client[settings.mongo_db]
        db[COL_CONVERSACIONES].create_index(
            [("google_sub", ASCENDING), ("actualizado_en", DESCENDING)]
        )
        db[COL_CHUNKS].create_index([("conversacion_id", ASCENDING), ("seq", ASCENDING)])
        db[COL_MODERACION_USUARIOS].create_index("identidad", unique=True)
        db[COL_MODERACION_USUARIOS].create_index(
            "last_inappropriate", expireAfterSeconds=30 * 24 * 3600
        )
        db[COL_MODERACION_LOG].create_index(
            [("identidad", ASCENDING), ("creado_en", DESCENDING)]
        )
        db[COL_MODERACION_LOG].create_index(
            "creado_en", expireAfterSeconds=90 * 24 * 3600
        )
        _db = db
        log.info("MongoDB connected (%s/%s).", settings.mongo_uri, settings.mongo_db)
    except Exception as e:  # noqa: BLE001
        log.warning("MongoDB unavailable (%s); chat will run statelessly.", e)
        _db = None
    return _db


def mongo_disponible() -> bool:
    return get_mongo_db() is not None
