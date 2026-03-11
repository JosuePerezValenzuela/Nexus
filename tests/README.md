# Test marker conventions

This project uses a single primary marker per test to keep CI lanes deterministic.

- `unit`: deterministic unit-level tests without external infra.
- `contract`: deterministic contract-level tests for graph/tool/API boundaries.
- `integration_light`: in-memory assembly tests across layers without real external services.
- `api`: HTTP behavior and compatibility tests.

Rules:

1. Every test must declare exactly one primary marker.
2. Do not stack primary markers on the same test.
3. `tests-fast` runs `-m "unit or contract"`.
4. `tests-full` runs `-m "integration_light or api"`.
