"""Unified console + rotating file logging configuration."""
import logging
from logging.handlers import RotatingFileHandler

from agent_widget.config.paths import LOGS

_configurado = False


def configurar_logging(level: int = logging.INFO) -> None:
    global _configurado
    if _configurado:
        return

    formato = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    consola = logging.StreamHandler()
    consola.setFormatter(formato)

    LOGS.mkdir(parents=True, exist_ok=True)
    archivo = RotatingFileHandler(
        LOGS / "agent_widget.log",
        maxBytes=5_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    archivo.setFormatter(formato)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(consola)
    root.addHandler(archivo)

    _configurado = True
