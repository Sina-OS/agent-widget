"""Repository layer for PostgreSQL + pgvector (with local SQLite dev fallback)."""
from __future__ import annotations

import logging
import os as _os
from datetime import datetime
from typing import Generic, TypeVar

from sqlalchemy import create_engine, delete, event, insert, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from agent_widget.config.credentials import DB_URL
from agent_widget.config.timezone import get_mexico_now
from agent_widget.db.models import Base, Supermercado

log = logging.getLogger(__name__)

T = TypeVar("T", bound=DeclarativeBase)

_engine = None
_SessionFactory = None


def get_engine():
    """Lazily initializes the shared SQLAlchemy engine and ensures pgvector/schema."""
    global _engine, _SessionFactory
    if _engine is not None:
        return _engine

    pool_kwargs: dict = {}
    if not DB_URL.startswith("sqlite"):
        pool_kwargs = {
            "pool_size": int(_os.getenv("DB_POOL_SIZE", "5")),
            "max_overflow": int(_os.getenv("DB_MAX_OVERFLOW", "5")),
            "pool_timeout": 30,
            "pool_recycle": 1800,
        }

    _engine = create_engine(
        DB_URL,
        connect_args={"timeout": 30} if DB_URL.startswith("sqlite") else {},
        pool_pre_ping=True,
        **pool_kwargs,
    )

    if DB_URL.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=30000")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    if DB_URL.startswith("postgresql"):
        with _engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

    Base.metadata.create_all(_engine)

    if DB_URL.startswith("postgresql"):
        with _engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_supermercados_producto_trgm "
                    "ON supermercados USING gin (producto gin_trgm_ops)"
                )
            )

    _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def _dialect_insert(engine, model):
    if engine.dialect.name == "postgresql":
        return pg_insert(model)
    return sqlite_insert(model)


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, db_url: str = DB_URL):
        self.engine = get_engine()
        self.Session = _SessionFactory

    def guardar_en_bulk(self, lista_datos: list[dict]) -> None:
        if not lista_datos:
            return
        with self.engine.begin() as conn:
            conn.execute(insert(self.model), lista_datos)

    def contar(self) -> int:
        with self.Session() as session:
            return session.query(self.model).count()

    def borrar_todo(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(delete(self.model))

    def _estado_cache(self, campo_fecha: str, evaluar_vigencia: bool = True) -> dict:
        columna = getattr(self.model, campo_fecha)
        with self.Session() as session:
            ultimo = (
                session.query(self.model)
                .filter(columna.is_not(None))
                .order_by(columna.desc())
                .first()
            )
        if ultimo is None:
            return {
                "ultima_actualizacion": None,
                "vigente": False if evaluar_vigencia else None,
            }
        return {
            "ultima_actualizacion": getattr(ultimo, campo_fecha),
            "vigente": ultimo.esta_vigente() if evaluar_vigencia else None,
        }


class SupermercadoRepository(BaseRepository[Supermercado]):
    model = Supermercado

    @staticmethod
    def _normalizar_producto(p: dict, ahora: datetime) -> dict | None:
        pid = p.get("pid", p.get("pid_origen"))
        try:
            pid = int(pid)
        except (ValueError, TypeError):
            return None

        nombre = " ".join(str(p.get("producto", "")).split()).strip()
        if not nombre:
            return None

        try:
            precio = float(p["precio"])
        except (KeyError, ValueError, TypeError):
            return None

        sub = p.get("subcategoria")
        return {
            "pid": pid,
            "producto": nombre,
            "precio": precio,
            "tienda": p.get("tienda") or "Default",
            "departamento": p.get("departamento") or "general",
            "categoria": p.get("categoria") or "general",
            "subcategoria": sub if sub not in ("", None) else None,
            "fecha_actualizacion": ahora,
        }

    def upsert_productos(self, productos: list[dict]) -> int:
        if not productos:
            return 0

        ahora = get_mexico_now()
        filas_por_pid: dict[int, dict] = {}
        for p in productos:
            fila = self._normalizar_producto(p, ahora)
            if fila is not None:
                filas_por_pid[fila["pid"]] = fila
        filas = list(filas_por_pid.values())
        if not filas:
            return 0

        incluir_embedding = False
        if DB_URL.startswith("postgresql"):
            from agent_widget.embedder.embeddings import get_embedding_service

            service = get_embedding_service()
            if service is not None:
                try:
                    vectores = service.vectorizar_productos(filas)
                    for fila, vec in zip(filas, vectores):
                        fila["embedding"] = vec
                    incluir_embedding = True
                except Exception as e:
                    log.error("Error generating product embeddings: %s", e)

        base = _dialect_insert(self.engine, self.model)
        set_ = {
            "producto": base.excluded.producto,
            "precio": base.excluded.precio,
            "departamento": base.excluded.departamento,
            "categoria": base.excluded.categoria,
            "subcategoria": base.excluded.subcategoria,
            "fecha_actualizacion": base.excluded.fecha_actualizacion,
        }
        if incluir_embedding:
            set_["embedding"] = base.excluded.embedding

        stmt = base.values(filas).on_conflict_do_update(
            index_elements=["pid"],
            set_=set_,
        )
        with self.engine.begin() as conn:
            conn.execute(stmt)
        return len(filas)

    @staticmethod
    def _normalizar_flyer_producto(
        p: dict,
        tienda: str,
        fuente: str,
        vig_inicio,
        vig_fin,
        ahora: datetime,
    ) -> dict | None:
        nombre = " ".join(str(p.get("producto") or p.get("name") or "").split()).strip()
        if not nombre:
            return None
        try:
            precio = float(p.get("precio", p.get("price")))
        except (TypeError, ValueError):
            return None
        if precio <= 0:
            return None

        def _limpio(*claves):
            for k in claves:
                v = p.get(k)
                if v not in (None, ""):
                    return " ".join(str(v).split()).strip()
            return None

        return {
            "pid": None,
            "producto": nombre,
            "precio": precio,
            "tienda": tienda,
            "fuente": fuente,
            "departamento": _limpio("departamento", "department") or "catalog",
            "categoria": _limpio("categoria", "category") or "catalog",
            "subcategoria": _limpio(
                "subcategoria",
                "tipo_oferta",
                "sale_type",
                "descripcion_oferta",
                "sale_description",
            ),
            "marca": _limpio("marca", "brand"),
            "unidad": _limpio("unidad", "unit"),
            "vigencia_inicio": vig_inicio or ahora.date(),
            "vigencia_fin": vig_fin,
            "fecha_actualizacion": ahora,
        }

    def upsert_flyer_productos(
        self,
        productos: list[dict],
        tienda: str,
        fuente: str = "flyer",
        vigencia_inicio=None,
        vigencia_fin=None,
    ) -> int:
        if not productos:
            return 0

        ahora = get_mexico_now()
        filas_por_clave: dict[tuple, dict] = {}
        for p in productos:
            fila = self._normalizar_flyer_producto(
                p, tienda, fuente, vigencia_inicio, vigencia_fin, ahora
            )
            if fila is not None:
                clave = (
                    fila["tienda"],
                    fila["producto"],
                    fila["fuente"],
                    fila["vigencia_inicio"],
                )
                filas_por_clave[clave] = fila
        filas = list(filas_por_clave.values())
        if not filas:
            return 0

        incluir_embedding = False
        if DB_URL.startswith("postgresql"):
            from agent_widget.embedder.embeddings import get_embedding_service

            service = get_embedding_service()
            if service is not None:
                try:
                    vectores = service.vectorizar_productos(filas)
                    for fila, vec in zip(filas, vectores):
                        fila["embedding"] = vec
                    incluir_embedding = True
                except Exception as e:
                    log.error("Error generating flyer embeddings: %s", e)

        base = _dialect_insert(self.engine, self.model)
        set_ = {
            "precio": base.excluded.precio,
            "departamento": base.excluded.departamento,
            "categoria": base.excluded.categoria,
            "subcategoria": base.excluded.subcategoria,
            "marca": base.excluded.marca,
            "unidad": base.excluded.unidad,
            "vigencia_fin": base.excluded.vigencia_fin,
            "fecha_actualizacion": base.excluded.fecha_actualizacion,
        }
        if incluir_embedding:
            set_["embedding"] = base.excluded.embedding

        stmt = base.values(filas).on_conflict_do_update(
            index_elements=["tienda", "producto", "fuente", "vigencia_inicio"],
            set_=set_,
        )
        with self.engine.begin() as conn:
            conn.execute(stmt)
        return len(filas)

    def buscar(
        self,
        q: str | None = None,
        tienda: str | None = None,
        departamento: str | None = None,
        categoria: str | None = None,
        fuente: str | None = None,
        solo_vigentes: bool = False,
        limit: int = 30,
    ) -> list[dict]:
        limit = max(1, min(int(limit), 100))

        with self.Session() as session:
            stmt = select(self.model)
            if tienda:
                stmt = stmt.where(self.model.tienda.ilike(tienda))
            if departamento:
                stmt = stmt.where(self.model.departamento.ilike(departamento))
            if categoria:
                stmt = stmt.where(self.model.categoria.ilike(categoria))
            if fuente:
                stmt = stmt.where(self.model.fuente.ilike(fuente))
            if solo_vigentes:
                hoy = get_mexico_now().date()
                stmt = stmt.where(
                    self.model.vigencia_inicio.is_(None)
                    | (self.model.vigencia_inicio <= hoy),
                    self.model.vigencia_fin.is_(None)
                    | (self.model.vigencia_fin >= hoy),
                )

            usar_vector = False
            if q:
                if DB_URL.startswith("postgresql"):
                    from agent_widget.embedder.embeddings import get_embedding_service

                    service = get_embedding_service()
                    if service is not None:
                        try:
                            vector = service.vectorizar_consulta(q)
                            stmt = stmt.where(
                                self.model.embedding.is_not(None)
                            ).order_by(self.model.embedding.cosine_distance(vector))
                            usar_vector = True
                        except Exception as e:
                            log.error("Vector search failed, falling back to text: %s", e)
                if not usar_vector:
                    stmt = stmt.where(self.model.producto.ilike(f"%{q}%")).order_by(
                        self.model.precio.asc()
                    )
            else:
                stmt = stmt.order_by(self.model.precio.asc())

            rows = session.execute(stmt.limit(limit)).scalars().all()
            return [
                {
                    "pid": r.pid,
                    "producto": r.producto,
                    "precio": r.precio,
                    "tienda": r.tienda,
                    "fuente": r.fuente,
                    "departamento": r.departamento,
                    "categoria": r.categoria,
                    "subcategoria": r.subcategoria,
                    "marca": r.marca,
                    "unidad": r.unidad,
                    "vigencia_inicio": r.vigencia_inicio,
                    "vigencia_fin": r.vigencia_fin,
                    "fecha_actualizacion": r.fecha_actualizacion,
                }
                for r in rows
            ]

    def estado_cache(self) -> dict:
        return self._estado_cache("fecha_actualizacion", evaluar_vigencia=False)
