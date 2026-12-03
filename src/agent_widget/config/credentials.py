"""Database URL resolution and external API credentials."""
import logging
import os

from dotenv import load_dotenv

from agent_widget.config.paths import DB

load_dotenv()

log = logging.getLogger(__name__)

ollama_api_key: str = os.getenv("OLLAMA_API_KEY", "")
google_api_key: str = os.getenv("GOOGLE_API_KEY", "")


def get_db_url() -> str:
    """
    Returns PostgreSQL URL when DB_HOST/DB_NAME/DB_USER/DB_PASSWORD are set,
    otherwise falls back to an ephemeral local SQLite database for quick dev.
    """
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    if all([host, name, user, password]):
        url = f"postgresql://{user}:{password}@{host}:{port}/{name}"
        log.info("Connecting to PostgreSQL: %s:%s/%s", host, port, name)
        return url

    DB.mkdir(parents=True, exist_ok=True)
    db_path = DB / "agent_widget_dev.db"
    log.info("Using local SQLite fallback: %s", db_path)
    return f"sqlite:///{db_path}"


DB_URL: str = get_db_url()
