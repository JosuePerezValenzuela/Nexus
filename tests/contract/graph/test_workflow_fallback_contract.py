import asyncio
from typing import Any, cast

import pytest

from app.graph.nodes import supervisor


class _Result:
    def __init__(self, next_value: str | None) -> None:
        self.next = next_value


class _StubChain:
    def __init__(
        self,
        result: _Result | None = None,
        should_fail: bool = False,
    ) -> None:
        self._result = result
        self._should_fail = should_fail

    async def ainvoke(self, _: dict[str, object]) -> _Result | None:
        if self._should_fail:
            raise RuntimeError("llm failed")
        return self._result


class _StubPrompt:
    def __init__(self, chain: _StubChain) -> None:
        self._chain = chain

    def __or__(self, _: object) -> _StubChain:
        return self._chain


class _StubLLM:
    def with_structured_output(self, *_: object, **__: object) -> object:
        return object()


class _StubLLMService:
    llm = _StubLLM()


@pytest.mark.contract
def test_supervisor_node_returns_finish_when_chain_returns_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supervisor, "prompt", _StubPrompt(_StubChain(result=None)))
    monkeypatch.setattr(supervisor, "get_llm_service", lambda: _StubLLMService())

    coroutine = cast(Any, supervisor.supervisor_node({"messages": [], "next": None}))
    result = cast(dict[str, str], asyncio.run(coroutine))

    assert result == {"next": "FINISH"}


@pytest.mark.contract
def test_supervisor_node_returns_finish_when_chain_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        supervisor,
        "prompt",
        _StubPrompt(_StubChain(result=None, should_fail=True)),
    )
    monkeypatch.setattr(supervisor, "get_llm_service", lambda: _StubLLMService())

    coroutine = cast(Any, supervisor.supervisor_node({"messages": [], "next": None}))
    result = cast(dict[str, str], asyncio.run(coroutine))

    assert result == {"next": "FINISH"}
