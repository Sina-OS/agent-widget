"""
Structured product extraction from catalog/flyer images using `VLMProvider`
with Pydantic schema validation and price sanity checks.
"""
from __future__ import annotations

import logging
from pathlib import Path

from pydantic import BaseModel, field_validator

from agent_widget.config.prompt import extract_zona_prompt, zona_schema_json
from agent_widget.vlm.factory import get_vlm_provider

log = logging.getLogger(__name__)

PRECIO_MIN = 0.0
PRECIO_MAX = 100_000.0

_EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp"}


class ProductoFlyer(BaseModel):
    producto: str
    marca: str | None = None
    precio: float | None = None
    unidad: str | None = None
    tipo_oferta: str | None = None
    descripcion_oferta: str | None = None

    @field_validator("producto")
    @classmethod
    def _producto_no_vacio(cls, v: str) -> str:
        v = " ".join(str(v).split()).strip()
        if not v:
            raise ValueError("empty product name")
        return v

    @field_validator("precio")
    @classmethod
    def _precio_plausible(cls, v: float | None) -> float | None:
        if v is None:
            return None
        if v <= PRECIO_MIN or v > PRECIO_MAX:
            return None
        return round(float(v), 2)


def extraer_zona(provider, imagen_path: str | Path) -> dict:
    """Runs VLM extraction on a single image crop and validates every product."""
    resultado = provider.extraer(
        str(imagen_path), prompt=extract_zona_prompt, formato=zona_schema_json
    )
    crudos = (resultado.datos or {}).get("productos") or []

    productos: list[dict] = []
    revisar = False
    for c in crudos:
        if not isinstance(c, dict):
            revisar = True
            continue
        try:
            p = ProductoFlyer(**c)
        except Exception as e:  # noqa: BLE001
            log.warning("Invalid product in %s: %s", imagen_path, e)
            revisar = True
            continue
        if p.precio is None:
            revisar = True
        productos.append(p.model_dump())

    return {"productos": productos, "revisar": revisar, "n": len(productos)}


def extraer_directorio(recortes_dir: str | Path) -> dict:
    """Runs VLM extraction over all images in `recortes_dir`."""
    provider = get_vlm_provider()
    if provider is None:
        raise RuntimeError(
            "VLM unavailable (check ENABLE_VLM and VLM_PROVIDER/VLM_MODEL)."
        )

    base = Path(recortes_dir)
    if not base.exists() or not base.is_dir():
        raise FileNotFoundError(f"Image directory not found: {base}")

    zonas: dict[str, dict] = {}
    total = 0
    for crop in sorted(base.iterdir()):
        if crop.suffix.lower() not in _EXTENSIONES:
            continue
        try:
            res = extraer_zona(provider, crop)
        except Exception as e:  # noqa: BLE001
            log.error("Error extracting %s: %s", crop.name, e)
            res = {"productos": [], "revisar": True, "n": 0, "error": str(e)}
        zonas[crop.name] = res
        total += res.get("n", 0)

    return {"zonas": zonas, "total_productos": total}
