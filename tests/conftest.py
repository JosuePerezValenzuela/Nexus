import os
import socket
from collections.abc import Callable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Protocol, cast

import pytest

from app.core.config import get_settings
from app.core.session import reset_session_providers
from app.graph.workflow import reset_graph_cache
from app.services.knowledge_service import reset_knowledge_service_cache
from app.services.llm_service import reset_llm_service_cache
from app.services.naive_service import reset_naive_rag_service_cache
from app.services.patient_service import reset_patient_service_cache


@dataclass
class SessionBoundaryTracker:
    events: list[str] = field(default_factory=lambda: [])
    factory_calls: int = 0
    enters: int = 0
    exits: int = 0
    service_calls: int = 0
    session: object = field(default_factory=object)


class _FakeSessionContext:
    def __init__(self, tracker: SessionBoundaryTracker) -> None:
        self._tracker = tracker

    async def __aenter__(self) -> object:
        self._tracker.events.append("enter")
        self._tracker.enters += 1
        return self._tracker.session

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        _ = (exc_type, exc, tb)
        self._tracker.events.append("exit")
        self._tracker.exits += 1
        return False


def _network_blocked(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("Network access is disabled for deterministic fast tests.")


class _MarkerAwareNode(Protocol):
    def get_closest_marker(self, name: str) -> object | None: ...


class _MarkerAwareRequest(Protocol):
    node: _MarkerAwareNode


class _MarkerAwareItem(Protocol):
    nodeid: str

    def get_closest_marker(self, name: str) -> object | None: ...


FakeSessionFactory = Callable[[], _FakeSessionContext]
PRIMARY_LAYER_MARKERS = ("unit", "contract", "integration_light", "api")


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
    config.addinivalue_line("markers", "contract: deterministic contract-level tests")
    config.addinivalue_line(
        "markers",
        "integration_light: in-memory assembly tests without external infra",
    )
    config.addinivalue_line("markers", "api: HTTP/API behavior compatibility tests")


def pytest_collection_modifyitems(
    config: Any,
    items: list[Any],
) -> None:
    _ = config
    errors: list[str] = []
    for raw_item in items:
        item = cast(_MarkerAwareItem, raw_item)
        marker_count = sum(
            1
            for marker_name in PRIMARY_LAYER_MARKERS
            if item.get_closest_marker(marker_name) is not None
        )
        if marker_count != 1:
            errors.append(
                f"{item.nodeid} must declare exactly one primary marker: "
                f"{', '.join(PRIMARY_LAYER_MARKERS)}"
            )

    if errors:
        raise pytest.UsageError("\n".join(errors))


@pytest.fixture(autouse=True)
def _reset_provider_caches() -> None:  # pyright: ignore[reportUnusedFunction]
    # Provider seams use process-level caches by design.
    # Resetting between tests keeps each test independent.
    get_settings.cache_clear()
    reset_session_providers()
    reset_graph_cache()
    reset_llm_service_cache()
    reset_knowledge_service_cache()
    reset_naive_rag_service_cache()
    reset_patient_service_cache()


@pytest.fixture
def fake_session_boundary() -> tuple[SessionBoundaryTracker, FakeSessionFactory]:
    tracker = SessionBoundaryTracker()

    def _factory() -> _FakeSessionContext:
        tracker.events.append("factory")
        tracker.factory_calls += 1
        return _FakeSessionContext(tracker)

    return tracker, _factory


@pytest.fixture(autouse=True)
def disable_network_for_fast_tests(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    marker_request = cast(_MarkerAwareRequest, request)
    is_fast_lane = (
        marker_request.node.get_closest_marker("unit") is not None
        or marker_request.node.get_closest_marker("contract") is not None
    )
    if not is_fast_lane:
        return

    monkeypatch.setattr(socket, "create_connection", _network_blocked)
    monkeypatch.setattr(socket.socket, "connect", _network_blocked)
