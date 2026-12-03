"""Typed application settings validated via pydantic-settings."""
import logging
import os
import secrets
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

log = logging.getLogger(__name__)


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: str = Field(default="dev", alias="WIDGET_ENV")
    secret_key: str = Field(default="", alias="SECRET_KEY")
    session_ttl_seconds: int = Field(default=60 * 60 * 24 * 14, alias="SESSION_TTL")

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=list, alias="CORS_ORIGINS"
    )

    # ── Agent / LLM Routing ───────────────────────────────────────────────
    enable_chat: bool = Field(default=True, alias="ENABLE_CHAT")
    llm_provider: str = Field(default="ollama", alias="LLM_PROVIDER")
    ollama_host: str = Field(default="http://localhost:11434", alias="OLLAMA_HOST")
    ollama_model: str = Field(default="qwen3:8b", alias="OLLAMA_MODEL")
    llm_temperature: float = Field(default=0.2, alias="LLM_TEMPERATURE")
    llm_max_iters: int = Field(default=6, alias="LLM_MAX_ITERS")

    # ── Query Moderation & Guardrails ─────────────────────────────────────
    enable_moderacion: bool = Field(default=False, alias="ENABLE_MODERACION")
    moderacion_model: str = Field(default="qwen3.5:9b", alias="MODERACION_MODEL")
    moderacion_host: str = Field(default="", alias="MODERACION_HOST")
    moderacion_timeout_s: float = Field(default=10.0, alias="MODERACION_TIMEOUT_S")

    # ── Vision-Language Catalog / Flyer Extraction ────────────────────────
    enable_vlm: bool = Field(default=False, alias="ENABLE_VLM")
    vlm_provider: str = Field(default="ollama", alias="VLM_PROVIDER")
    vlm_model: str = Field(default="qwen2.5vl:7b", alias="VLM_MODEL")
    vlm_host: str = Field(default="http://localhost:11434", alias="VLM_HOST")

    # ── Conversation History & Moderation State (MongoDB) ─────────────────
    mongo_uri: str = Field(default="mongodb://localhost:27017", alias="MONGO_URI")
    mongo_db: str = Field(default="agent_widget", alias="MONGO_DB")
    chat_max_conversaciones: int = Field(default=5, alias="CHAT_MAX_CONVERSACIONES")
    chat_chunk_size: int = Field(default=15, alias="CHAT_CHUNK_SIZE")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def is_prod(self) -> bool:
        return self.environment.lower() in {"prod", "production"}

    @property
    def cookie_secure(self) -> bool:
        return self.is_prod

    def resolved_secret_key(self) -> str:
        if self.secret_key:
            return self.secret_key
        if self.is_prod:
            raise RuntimeError(
                "SECRET_KEY is required in production to sign sessions."
            )
        log.warning(
            "SECRET_KEY not configured; using ephemeral development key."
        )
        return secrets.token_urlsafe(48)


settings = AppSettings()
SESSION_SECRET: str = settings.resolved_secret_key()

_DEFAULT_DB_PASSWORDS = {"widget_dev_password", "sina_password"}

if settings.is_prod:
    if os.getenv("DB_PASSWORD") in _DEFAULT_DB_PASSWORDS:
        raise RuntimeError(
            "DB_PASSWORD uses the repository example value; rotate before starting in prod."
        )
