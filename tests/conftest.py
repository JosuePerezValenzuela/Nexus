import os

import pytest

from app.core.config import get_settings
from app.core.session import reset_session_providers
from app.graph.workflow import reset_graph_cache
from app.services.knowledge_service import reset_knowledge_service_cache
from app.services.llm_service import reset_llm_service_cache
from app.services.patient_service import reset_patient_service_cache


def _set_default_test_env() -> None:
    os.environ.setdefault("ENVIRONMENT", "test")
    os.environ.setdefault("POSTGRES_SERVER", "localhost")
    os.environ.setdefault("POSTGRES_PORT", "5432")
    os.environ.setdefault("POSTGRES_USER", "postgres")
    os.environ.setdefault("POSTGRES_PASSWORD", "postgres")
    os.environ.setdefault("POSTGRES_DB", "nexus")
    os.environ.setdefault("HF_TOKEN", "dummy-token")
    os.environ.setdefault("LLM_HOST", "http://localhost:8001/v1")
    os.environ.setdefault("VLLM_API_KEY", "dummy-key")
    os.environ.setdefault("LLM_MODEL_NAME", "dummy-model")


_set_default_test_env()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "unit: deterministic unit-level tests")
    config.addinivalue_line(
        "markers", "contract: deterministic contract-level tests"
    )


@pytest.fixture(autouse=True)
def _reset_provider_caches() -> None:  # pyright: ignore[reportUnusedFunction]
    # Provider seams use process-level caches by design.
    # Resetting between tests keeps each test independent.
    get_settings.cache_clear()
    reset_session_providers()
    reset_graph_cache()
    reset_llm_service_cache()
    reset_knowledge_service_cache()
    reset_patient_service_cache()
