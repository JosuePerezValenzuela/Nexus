import importlib
import sys

import pytest


def _clear_modules(*module_names: str) -> None:
    for module_name in module_names:
        sys.modules.pop(module_name, None)


@pytest.mark.unit
def test_importing_agent_endpoint_is_side_effect_safe() -> None:
    _clear_modules(
        "app.api.v1.endpoints.agent",
        "app.graph.workflow",
        "app.services.llm_service",
        "app.services.knowledge_service",
        "app.services.patient_service",
        "app.core.session",
    )

    agent_module = importlib.import_module("app.api.v1.endpoints.agent")
    llm_module = importlib.import_module("app.services.llm_service")
    knowledge_module = importlib.import_module("app.services.knowledge_service")
    patient_module = importlib.import_module("app.services.patient_service")
    session_module = importlib.import_module("app.core.session")

    assert hasattr(agent_module, "router")
    # The endpoint still imports workflow's compatibility `graph` singleton.
    # During phase 1 we only enforce that heavyweight model artifacts are not
    # loaded as import side effects.
    if llm_module._llm_service_cache is not None:
        assert llm_module._llm_service_cache._embeddings is None
    assert knowledge_module._knowledge_service_cache is None
    assert patient_module._patient_service_cache is None
    assert session_module._engine_cache is None


@pytest.mark.unit
def test_importing_workflow_module_does_not_boot_heavy_providers() -> None:
    _clear_modules(
        "app.graph.workflow",
        "app.services.llm_service",
        "app.services.knowledge_service",
        "app.services.patient_service",
        "app.core.session",
    )

    workflow_module = importlib.import_module("app.graph.workflow")
    llm_module = importlib.import_module("app.services.llm_service")
    knowledge_module = importlib.import_module("app.services.knowledge_service")
    patient_module = importlib.import_module("app.services.patient_service")
    session_module = importlib.import_module("app.core.session")

    assert hasattr(workflow_module, "graph")
    assert llm_module._llm_service_cache is None
    assert knowledge_module._knowledge_service_cache is None
    assert patient_module._patient_service_cache is None
    assert session_module._engine_cache is None
