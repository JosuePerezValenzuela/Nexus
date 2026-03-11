from functools import lru_cache
from typing import Any, Literal

from pydantic import PostgresDsn, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Configuracion general}
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Nexus Health"
    VERSION: str = "0.1.0"

    # Configuracion de Base de datos
    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str

    # Variables de IA
    HF_TOKEN: str
    LLM_HOST: str
    VLLM_API_KEY: str
    LLM_MODEL_NAME: str

    # RAG Settings
    RAG_CHUNK_SIZE: int = 1200
    RAG_CHUNK_OVERLAP: int = 300
    RAG_RERANKER_MODEL: str = "ms-marco-MiniLM-L-12-v2"
    RAG_TEMP_DIR: str = "/tmp/nexus_uploads"

    # computed_field calcula la URL automaticamente basandonos en los campos anteriores
    @computed_field
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> PostgresDsn:
        return PostgresDsn.build(
            scheme="postgresql+asyncpg",  # Driver moderno para PostgreSQL
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=self.POSTGRES_DB,
        )

    # Seguridad (CORS)
    # Pydantic convierte automaticamente una string
    # '["a", "b"]' a una lista de python
    BACKEND_CORS_ORIGINS: list[str] = []

    # Entorno
    ENVIRONMENT: Literal["local", "test", "staging", "production"] = "local"

    # Safety gate
    SAFETY_GATE_ENABLED: bool = False
    SAFETY_GATE_STRICT_MODE: bool = True
    SAFETY_GATE_MAX_REASON_CODES: int = 5
    SAFETY_GATE_EXPOSE_METADATA: bool = False

    @model_validator(mode="after")
    def set_test_safety_defaults(self) -> "Settings":
        if (
            self.ENVIRONMENT == "test"
            and "SAFETY_GATE_ENABLED" not in self.model_fields_set
        ):
            self.SAFETY_GATE_ENABLED = True  # type: ignore
        return self

    # Configuracion de Pydantic para leer el .env
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",  # Si se tienen varaibles extras no dar error
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore


class _SettingsShim:
    """Compatibility shim to avoid eager settings creation on import."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_settings(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(get_settings(), name, value)


# Temporary compatibility alias.
# Why this exists: direct `settings = get_settings()` at import time makes tests
# harder to isolate because imports eagerly create runtime state.
settings = _SettingsShim()
