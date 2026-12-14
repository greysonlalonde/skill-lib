# Coverage, parallel runs, and CI

Measure branch coverage, run suites safely in parallel with `pytest-xdist`, eliminate flaky and slow tests, and configure CI.

## Coverage

```bash
uv add --dev pytest-cov
uv run pytest --cov                                # Use pyproject.toml settings
uv run pytest --cov --cov-report=term-missing      # Show uncovered lines
uv run pytest --cov --cov-report=html              # Write htmlcov/index.html
uv run pytest --cov --cov-report=xml               # Write coverage.xml for CI
uv run pytest --cov --cov-fail-under=90            # Fail below 90 percent
```

`pytest-cov` automatically merges coverage data across `pytest-xdist` workers.

```toml
[tool.coverage.run]
source = ["myapp"]
branch = true

[tool.coverage.report]
show_missing = true
skip_covered = true
fail_under = 90
exclude_also = [
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
    "@overload",
]
```

- Enable `branch = true` to check both sides of conditionals.
- Set `source` so unimported modules count toward coverage.
- Use `exclude_also` rather than `exclude_lines`, which overrides defaults and drops `# pragma: no cover`.
- Mark unreachable lines with `# pragma: no cover`.
- Treat uncovered lines as untested and covered lines as unproven because coverage measures execution, not assertion quality. Set `fail_under` slightly below current coverage to catch regressions rather than writing tests to pad numbers.

## Parallel runs with `pytest-xdist`

Run with `-n auto --dist=loadfile` to spawn one worker per CPU while keeping tests from the same file on one worker.

```bash
uv run pytest -n 0          # Single process for debugging
uv run pytest -n 4          # Four workers
```

- `session` fixtures run once per worker process.
- Isolate shared files, ports, and databases using `tmp_path`, port `0`, and `worker_id`.
- Keep tests independent of execution order.
- Pass `-n 0` for tiny suites where worker startup overhead outweighs parallelism.

## Flaky tests

Diagnose and fix intermittent failures rather than masking them with rerun plugins; use reruns only temporarily alongside a tracking issue.

| Cause | Symptom | Fix |
|---|---|---|
| Shared state | Fails only alongside other tests | Reset globals, caches, and environment in a fixture |
| Order dependence | Fails shuffled or under xdist | Give tests independent setup |
| Real clock | Fails near midnight or under load | Freeze time with `time-machine` |
| Real sleep as wait | Fails under load | Wait on an event or poll with a deadline |
| Unordered data | Fails intermittently | Sort before comparing or compare sets |
| Shared port or file | Fails under xdist | Use port `0` and `tmp_path` |
| Unseeded randomness | Fails rarely | Inject a seeded `random.Random` |

```bash
uv run pytest -n 0 tests/test_a.py tests/test_b.py                   # Run two files in fixed order
uv run pytest --lf -n 0 -x                                           # Isolate last failures
uv run pytest --count=50 -x tests/test_orders.py::test_total         # Repeat with pytest-repeat
```

Use `pytest-randomly` to shuffle test order and reproduce failures with `--randomly-seed=<seed>`.

## Slow tests

Profile slow setup, call, and teardown phases with:

```bash
uv run pytest --durations=10 --durations-min=0.5
```

- Widen fixture scope for expensive read-only setup.
- Replace real sleeps with controlled clocks.
- Fake network and database round trips in unit tests while keeping a smaller integration suite.
- Mark tests exceeding one second as `slow`, skip locally with `-m "not slow"`, and run the full suite in CI.

## Warnings as errors

```toml
[tool.pytest]
filterwarnings = [
    "error",
    "ignore:pkg_resources is deprecated:DeprecationWarning",
]
```

Place `"error"` first to fail on project warnings immediately, followed by targeted `"ignore:..."` entries for third-party warnings; later rules take precedence.

## GitHub Actions

```yaml
name: tests

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.13", "3.14", "3.15"]
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10
        with:
          python-version: ${{ matrix.python-version }}
      - run: uv sync --locked
      - run: uv run pytest --cov --cov-report=xml --junit-xml=junit.xml
      - uses: actions/upload-artifact@v7
        if: always()
        with:
          name: test-results-${{ matrix.python-version }}
          path: |
            junit.xml
            coverage.xml
```

- Run `uv sync --locked` so CI fails when `uv.lock` drifts out of date.
- Set `fail-fast: false` so remaining matrix Python versions finish after one failure.
- Set `if: always()` on artifact upload so failure reports persist.
