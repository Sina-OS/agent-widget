"""Pure progressive ban escalation, forgiveness window, and sanction messages."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

SANCIONES: dict[int, timedelta | None] = {
    1: None,
    2: timedelta(minutes=1),
    3: timedelta(minutes=3),
    4: timedelta(minutes=10),
    5: timedelta(hours=1),
    6: timedelta(days=1),
    7: timedelta(days=7),
}
SANCION_TOPE = SANCIONES[7]

_UMBRAL_SANCION_CORTA = timedelta(hours=1)
_VENTANA_PERDON = timedelta(hours=1)


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def calcular_sancion(tries: int) -> timedelta | None:
    if tries >= 7:
        return SANCION_TOPE
    return SANCIONES.get(max(tries, 1))


def aplica_perdon(
    ahora: datetime,
    last_inappropriate: datetime | None,
    sancion_previa: timedelta | None,
) -> bool:
    if last_inappropriate is None:
        return False
    if ahora - last_inappropriate <= _VENTANA_PERDON:
        return False
    return sancion_previa is None or sancion_previa < _UMBRAL_SANCION_CORTA


def _formatear_duracion(sancion: timedelta) -> str:
    segundos = int(sancion.total_seconds())
    if segundos < 3600:
        minutos = max(segundos // 60, 1)
        return f"{minutos} minuto{'s' if minutos != 1 else ''}"
    if segundos < 86400:
        horas = segundos // 3600
        return f"{horas} hora{'s' if horas != 1 else ''}"
    dias = segundos // 86400
    return f"{dias} día{'s' if dias != 1 else ''}"


def mensaje_sancion(sancion: timedelta | None) -> str:
    if sancion is None:
        return (
            "Tu mensaje fue marcado como inapropiado. Esta es una advertencia: "
            "si continúas, tu acceso al asistente se suspenderá temporalmente."
        )
    return (
        "Tu mensaje fue marcado como inapropiado. Tu acceso al asistente queda "
        f"suspendido por {_formatear_duracion(sancion)}."
    )


def mensaje_tiempo_restante(banned_until: datetime, ahora: datetime) -> str:
    restante = banned_until - ahora
    total_min = max(int(restante.total_seconds() + 59) // 60, 1)
    horas, minutos = divmod(total_min, 60)
    if horas and minutos:
        detalle = (
            f"{horas} hora{'s' if horas != 1 else ''} y "
            f"{minutos} minuto{'s' if minutos != 1 else ''}"
        )
    elif horas:
        detalle = f"{horas} hora{'s' if horas != 1 else ''}"
    else:
        detalle = f"{minutos} minuto{'s' if minutos != 1 else ''}"
    return (
        "Tu acceso al asistente está suspendido temporalmente. "
        f"Podrás volver a escribir en {detalle}."
    )
