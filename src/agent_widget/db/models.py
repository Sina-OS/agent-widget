"""SQLAlchemy catalog model with pgvector embeddings."""
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, mapped_column

Base = declarative_base()


class Supermercado(Base):
    """
    Product & price catalog table supporting both structured imports (`pid`)
    and VLM/flat-file promo items (`fuente="flyer"` with validity dates) plus
    pgvector semantic search (`embedding`).
    """
    __tablename__ = "supermercados"

    id = Column(Integer, primary_key=True, autoincrement=True)
    producto = Column(String, nullable=False)
    precio = Column(Float, nullable=False)
    pid = Column(Integer, nullable=True, unique=True)
    tienda = Column(String, default="Default")
    departamento = Column(String, nullable=False, default="general")
    categoria = Column(String, nullable=False, default="general")
    subcategoria = Column(String, nullable=True)
    fuente = Column(String, nullable=False, default="catalog", server_default="catalog")
    marca = Column(String, nullable=True)
    unidad = Column(String, nullable=True)
    vigencia_inicio = Column(Date, nullable=True)
    vigencia_fin = Column(Date, nullable=True)
    embedding = mapped_column(Vector(), nullable=True)
    fecha_actualizacion = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        UniqueConstraint(
            "tienda", "producto", "fuente", "vigencia_inicio", name="uq_super_flyer"
        ),
        Index("ix_supermercado_pid", "pid"),
        Index("ix_supermercado_departamento", "departamento"),
        Index("ix_supermercado_categoria", "categoria"),
        Index("ix_supermercado_fuente", "fuente"),
    )

    def __repr__(self) -> str:
        return (
            f"<Supermercado(id={self.id}, producto='{self.producto}', "
            f"precio={self.precio}, tienda='{self.tienda}')>"
        )
