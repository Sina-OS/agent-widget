"""Batch backfill CLI to (re)compute pgvector embeddings for catalog products."""
from __future__ import annotations

import argparse
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from agent_widget.config.credentials import DB_URL

log = logging.getLogger(__name__)

_LOTE = 128


def backfill_embeddings(solo_faltantes: bool = True) -> dict:
    if not DB_URL.startswith("postgresql"):
        raise RuntimeError("Embedding backfill requires PostgreSQL (pgvector).")

    from agent_widget.embedder.embeddings import get_embedding_service

    service = get_embedding_service()
    if service is None:
        raise RuntimeError(
            "Embedding service unavailable: run with ENABLE_EMBEDDINGS=1 and model pulled."
        )

    from agent_widget.db.models import Supermercado
    from agent_widget.db.repository import SupermercadoRepository

    repo = SupermercadoRepository(db_url=DB_URL)
    resumen = {"procesados": 0, "lotes": 0}

    with Session(repo.engine) as session:
        stmt = select(Supermercado)
        if solo_faltantes:
            stmt = stmt.where(Supermercado.embedding.is_(None))
        filas = session.scalars(stmt).all()
        print(
            f"[+] Products to vectorize: {len(filas)}"
            f" ({'missing only' if solo_faltantes else 'all'})"
        )

        for i in range(0, len(filas), _LOTE):
            lote = filas[i : i + _LOTE]
            dicts = [
                {
                    "producto": f.producto,
                    "tienda": f.tienda,
                    "precio": float(f.precio or 0.0),
                }
                for f in lote
            ]
            vectores = service.vectorizar_productos(dicts)
            for fila, vector in zip(lote, vectores):
                fila.embedding = vector
            session.commit()
            resumen["procesados"] += len(lote)
            resumen["lotes"] += 1
            print(f"  [+] {resumen['procesados']}/{len(filas)}")

    return resumen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="(Re)generate catalog embeddings.")
    parser.add_argument(
        "--todos",
        action="store_true",
        help="regenerate ALL vectors (default: only products missing embeddings)",
    )
    args = parser.parse_args()
    print(backfill_embeddings(solo_faltantes=not args.todos))
