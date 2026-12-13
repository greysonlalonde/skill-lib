# Benchmarking

Measure small Python snippets reliably with `timeit` and track performance regressions with `pytest-benchmark`.

## `timeit`

```bash
python -m timeit -s "data = list(range(1000))" "sum(data)"
```

```python
import timeit

data = list(range(1000))

runs = timeit.repeat(lambda: sum(data), number=10_000, repeat=5)
per_call = min(runs) / 10_000

assert per_call < 0.001
```

- Set `number` for calls per run and `repeat` for total runs; `python -m timeit` auto-selects `number` and reports the best of 5 runs.
- **Report the minimum across runs**, because background OS noise only adds latency.
- Place setup in `-s` or outside the timed callable so setup time is excluded.

## Fair comparison rules

- Benchmark realistic workloads and input sizes first; a 2x gain on 1% of runtime saves 0.5%.
- Compare on identical hardware, Python versions, and builds, because timings shift across 3.11, 3.13, and 3.15.
- Close heavy background apps and run enough iterations per sample to span several milliseconds.
- Assert identical outputs from old and new implementations before comparing timings.
- Ignore differences under 10%, which fall within normal machine noise.
- Record Python version, input size, and before-and-after numbers alongside performance changes.

## `pytest-benchmark`

```python
import pytest
from pytest_benchmark.fixture import BenchmarkFixture


def squares(count: int) -> list[int]:
    """Build a list of squared integers."""
    return [number**2 for number in range(count)]


@pytest.mark.benchmark(group="squares")
def test_squares(benchmark: BenchmarkFixture) -> None:
    result = benchmark(squares, 10_000)
    assert len(result) == 10_000
```

```bash
uv add --dev pytest-benchmark
uv run pytest --benchmark-only
uv run pytest --benchmark-autosave
uv run pytest --benchmark-compare --benchmark-compare-fail=mean:10%
```

- `benchmark(fn, *args)` returns the function's output so tests can assert correctness on the same call.
- Save baselines with `--benchmark-autosave` and compare against them with `--benchmark-compare`; reserve `--benchmark-compare-fail` for quiet, dedicated machines rather than noisy shared CI runners.
- Use `pytest-benchmark >= 5.3.1` with pytest 9.2+, and pass `--benchmark-skip` to omit benchmarks during regular test runs.
