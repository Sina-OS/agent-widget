"""Timezone utilities (defaulting to America/Mexico_City)."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

MEXICO_TZ = ZoneInfo("America/Mexico_City")


def get_mexico_now() -> datetime:
    return datetime.now(MEXICO_TZ)


def get_mexico_today() -> datetime:
    now = get_mexico_now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def to_mexico_tz(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MEXICO_TZ)
