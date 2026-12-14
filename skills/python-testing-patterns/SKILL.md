---
name: python-testing-patterns
description: Write and run Python tests with pytest 9 on Python 3.13 to 3.15. Covers test layout and naming, assertions, exception and warning checks, fixtures, parametrization, subtests, markers, mocking with unittest.mock, fakes, frozen time, HTTP mocking with respx and pytest-httpx, property-based tests with Hypothesis, SQLAlchemy transaction isolation, coverage, pytest-xdist, and CI. Use when writing, reviewing, or debugging Python tests, setting up a test suite, or fixing slow or flaky tests.
---

# Python testing patterns

Write isolated, deterministic Python tests with pytest 9.2 on Python 3.13 to 3.15.

## Setup and layout

```bash
uv add --dev pytest pytest-asyncio pytest-xdist pytest-timeout pytest-recording pytest-cov
```

```text
src/myapp/
  orders.py
tests/
  conftest.py
  test_orders.py
  integration/
    conftest.py
    test_orders_api.py
```

- Name one test file per module as `test_<module>.py`, and name tests for behavior: `test_<unit>_<condition>_<result>`.
- Configure pytest with `-n auto --dist=loadfile --timeout=60 --block-network --import-mode=importlib` so suites run in parallel, fail on live sockets, enforce timeouts, and avoid `tests/__init__.py`.
- Place shared test helpers in `conftest.py` fixtures or in the package; never import one test file from another.

## Running tests

```bash
uv run pytest                                            # Run entire suite
uv run pytest tests/test_orders.py                       # Run one file
uv run pytest tests/test_orders.py::test_total_adds_tax  # Run one test
uv run pytest -k "total and not tax"                     # Filter by name expression
uv run pytest -m "not slow"                              # Filter by marker
uv run pytest -x                                         # Stop on first failure
uv run pytest --lf                                       # Rerun last failures
uv run pytest --sw                                       # Stop on failure and resume there next run
uv run pytest -n 0 --pdb                                 # Debug in one process on failure
uv run pytest -n 0 -s                                    # Show stdout in one process
uv run pytest --durations=10                             # Show ten slowest tests
uv run pytest --collect-only -q                          # List collected tests
uv run pytest --fixtures                                 # List available fixtures
```

Pass `-n 0` with `--pdb` or `-s`, because xdist workers do not own the terminal.

## Core rules

- Test behavior through public interfaces; reading private attributes breaks on refactoring.
- Cover error paths, empty inputs, and boundary values alongside normal cases.
- Replace only external boundaries such as network, clock, randomness, and external services, and use real objects for project code.
- Prefer small fake classes over bare `Mock` instances so interface changes fail type checking.
- Verify new tests fail when behavior breaks before trusting them.
- Never call `time.sleep` in tests; control the clock or wait on an event.
- Keep branching and loops out of test bodies; use `parametrize` or `subtests`.
- Fix or delete flaky tests instead of rerunning until green.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Passes alone, fails in suite | Shared mutable state across tests | Reset globals, caches, and environment in a fixture |
| `fixture 'x' not found` | Fixture lives outside pytest's lookup path | Move it to `conftest.py` at or above the test directory |
| Network error from `--block-network` | Test opens a live socket | Fake the HTTP layer with `respx` or `pytest-httpx` |
| `'slow' not found in markers` | Unregistered marker | Register it under `markers` in `pyproject.toml` |
| Async test not natively supported | Missing `@pytest.mark.asyncio` in strict mode | Add the marker |
| Patch has no effect | Patched at definition instead of lookup site | Patch the name inside the module under test |
| `Timeout >60.0s` | Blocking call waiting indefinitely | Locate the blocking call before raising the limit |

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| Test structure, assertions, exceptions, and warnings | [references/assertions-and-exceptions.md](references/assertions-and-exceptions.md) |
| Setup, teardown, scopes, `conftest.py`, and built-in fixtures | [references/fixtures.md](references/fixtures.md) |
| Parametrization, subtests, skips, `xfail`, and custom markers | [references/parametrize-and-markers.md](references/parametrize-and-markers.md) |
| Fakes, `unittest.mock`, time freezing, HTTP mocking, and RNG | [references/mocking.md](references/mocking.md) |
| Property-based testing with Hypothesis | [references/property-based.md](references/property-based.md) |
| SQLAlchemy transaction isolation and parallel DB tests | [references/databases.md](references/databases.md) |
| Coverage, `pytest-xdist`, flaky/slow tests, warnings, and CI | [references/coverage-and-ci.md](references/coverage-and-ci.md) |
