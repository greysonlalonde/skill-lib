# CPU profiling

Locate CPU hotspots in scripts, live processes, and individual functions using Python 3.15 `profiling.sampling`, `cProfile`, `py-spy` 0.4, `line_profiler` 5.1, and `pyinstrument` 5.1.

## Tool selection

| Question | Tool |
|---|---|
| Which functions dominate a runnable script? | `cProfile`, or `profiling.sampling run` on 3.15+ |
| What is a live process doing right now? | `py-spy dump`, or `profiling.sampling dump` on 3.15+ |
| Where does a live service spend time? | `py-spy record`, or `profiling.sampling attach` on 3.15+ |
| Which line inside a function is slow? | `line_profiler` |
| Where does async code wait? | `profiling.sampling run --async-aware`, or `pyinstrument` |
| How fast is a small snippet? | `timeit`; see [benchmarking.md](benchmarking.md) |

- Tracing profilers such as `cProfile` record exact call counts but add significant overhead on code with many small calls.
- Sampling profilers inspect stacks periodically with minimal overhead, work on live processes, and may miss ultra-short calls.

## `cProfile`

```bash
python -m cProfile -o profile.prof script.py
python -m pstats profile.prof
```

Inside `pstats`, run `sort cumtime` followed by `stats 15`.

From Python code:

```python
import cProfile
import io
import pstats


def parse(count: int) -> list[int]:
    """Parse integers from strings."""
    return [int(text) for text in map(str, range(count))]


def total(count: int) -> int:
    """Sum parsed integers."""
    return sum(parse(count))


with cProfile.Profile() as profiler:
    total(200_000)

report = io.StringIO()
stats = pstats.Stats(profiler, stream=report)
stats.sort_stats(pstats.SortKey.CUMULATIVE).print_stats(5)

assert "parse" in report.getvalue()
assert "cumulative" in report.getvalue()
```

- Sort by `CUMULATIVE` to locate expensive call trees and by `TIME` to find functions whose own body is slow.
- On Python 3.15+, `cProfile` aliases `profiling.tracing`.

## Reading `pstats` columns

| Column | Meaning |
|---|---|
| `ncalls` | Call count; `3/1` indicates 3 total calls and 1 non-recursive call |
| `tottime` | Time spent in the function body, excluding callees |
| `cumtime` | Time spent in the function and callees combined |
| `percall` | Preceding time column divided by `ncalls` |

- High `cumtime` with low `tottime`: drill into callees.
- High `tottime`: optimize loops inside the function body.
- High `ncalls` with tiny `percall`: reduce call frequency.
- Compare functions relatively under `cProfile` because tracing inflates absolute times, then verify fixes with plain wall-clock timings.

## Python 3.15 sampling profiler

`profiling.sampling` ships in the standard library starting in Python 3.15:

```bash
python -m profiling.sampling run script.py
python -m profiling.sampling run --flamegraph -o profile.html script.py
python -m profiling.sampling run -m mypackage.cli
python -m profiling.sampling attach --live 12345
python -m profiling.sampling dump 12345
```

- `run` prints a `pstats` table by default; pass `--flamegraph` for HTML flamegraphs or `--gecko` for Firefox Profiler exports.
- Choose `--mode wall` for total time, `--mode cpu` to exclude I/O waits, or `--mode gil` to measure GIL hold time.
- Pass `-a` to sample across threads, `--async-aware` to track asyncio tasks, `-d SECONDS` to bound duration, and `-r RATE` to set sample frequency.
- Because sampling reads from a separate process, macOS requires `sudo` for `profiling.sampling` subcommands, and Linux requires ptrace permissions for `attach` and `dump`.

## `py-spy`

Use `py-spy` on Python versions before 3.15 without modifying target code:

```bash
uvx py-spy dump --pid 12345
uvx py-spy top --pid 12345
uvx py-spy record -o profile.svg --pid 12345
uvx py-spy record -o profile.svg -- python script.py
```

- Run `dump` on hung processes to print current thread stacks once.
- Run `record` to generate SVG flamegraphs where bar width reflects sample share.
- Pass `--idle` to include waiting threads and `--native` to include C extension frames on Linux and Windows.
- Require `sudo` on macOS and `SYS_PTRACE` inside Linux containers.

## `line_profiler`

Apply `line_profiler` to one or two hot functions after `cProfile` identifies them:

```python
from line_profiler import LineProfiler


def normalize(values: list[float]) -> list[float]:
    """Scale values so the maximum equals 1."""
    largest = max(values)
    scaled = []
    for value in values:
        scaled.append(value / largest)
    return scaled


profiler = LineProfiler()
wrapped = profiler(normalize)
result = wrapped([float(n) for n in range(1, 50_001)])

assert result[-1] == 1.0
profiler.print_stats()
```

Or decorate targets with `@profile` and run under `kernprof`:

```bash
uv run --with line-profiler kernprof -l -v script.py
```

- Read `Time` for total line time, `Hits` for execution count, and `% Time` for function share.
- Import `from line_profiler import profile` when scripts must also run outside `kernprof`.

## Timing code blocks

```python
import time
from collections.abc import Generator
from contextlib import contextmanager

timings: dict[str, float] = {}


@contextmanager
def timed(label: str) -> Generator[None]:
    """Record wall-clock duration of the wrapped block."""
    start = time.perf_counter()
    try:
        yield
    finally:
        timings[label] = time.perf_counter() - start


with timed("sort"):
    sorted(range(200_000), reverse=True)

assert timings["sort"] > 0
```

- Measure durations with `time.perf_counter()`, not `time.time()`, which can jump on clock adjustments.
- Compare with `time.process_time()` to separate CPU work from waiting, and keep lightweight stage timers in production metrics.
