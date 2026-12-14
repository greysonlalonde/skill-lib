# Memory

Measure Python and native allocations, diagnose leaks, stream large datasets, shrink object footprints, and bound caches.

## Tool selection

| Question | Tool |
|---|---|
| Which Python lines allocate the most? | `tracemalloc` in the standard library |
| What drives peak memory including C and Rust extensions? | `memray` |
| Is memory growing over time? | Diff two `tracemalloc` snapshots, or `memray run --live` |
| How large is one shallow object? | `sys.getsizeof` |

`sys.getsizeof` measures only the object header and pointer array, not referenced items. Avoid unmaintained `memory_profiler`.

## `tracemalloc`

```python
import tracemalloc


def build_index(count: int) -> dict[int, str]:
    """Build a large integer-to-string dictionary."""
    return {number: str(number) * 10 for number in range(count)}


tracemalloc.start()
index = build_index(100_000)
current, peak = tracemalloc.get_traced_memory()
snapshot = tracemalloc.take_snapshot()
tracemalloc.stop()

top = snapshot.statistics("lineno")[0]

assert peak >= current > 5_000_000
assert top.size > 5_000_000
assert top.traceback[0].filename == __file__
assert len(index) == 100_000
```

- Read live and peak bytes with `get_traced_memory()`, and rank allocation sites with `snapshot.statistics("lineno")`.
- Pass a frame depth such as `tracemalloc.start(25)` and inspect `statistics("traceback")` to see callers.
- Enable `tracemalloc` only during profiling runs because tracing adds CPU and memory overhead and omits non-Python C allocations.

## `memray`

Run `memray` on Linux and macOS to track both Python and native allocations:

```bash
uv run --with memray memray run -o out.bin script.py
uv run --with memray memray flamegraph out.bin
uv run --with memray memray summary out.bin
uv run --with memray memray run --live script.py
uv run --with memray memray attach 12345
```

- Generate peak-memory HTML flamegraphs with `memray flamegraph out.bin`, or inspect unfreed allocations with `PYTHONMALLOC=malloc` and `memray flamegraph --leaks out.bin`.
- Pass `--native` to `memray run` to include C and Rust frames.
- Enforce test memory ceilings with `pytest --memray` and `@pytest.mark.limit_memory("50 MB")`.

## Finding leaks

Steady per-request memory growth usually stems from module-level collections, unbounded caches, callback registries, or closures retaining request objects.

```python
import tracemalloc

history: list[bytes] = []


def handle_request(payload: bytes) -> int:
    """Handle a request and retain its payload."""
    history.append(payload)
    return len(payload)


tracemalloc.start()
before = tracemalloc.take_snapshot()
for _ in range(1000):
    handle_request(bytes(10_000))
after = tracemalloc.take_snapshot()
tracemalloc.stop()

growth = after.compare_to(before, "lineno")[0]

assert growth.size_diff > 9_000_000
assert growth.count_diff >= 1000
```

- Snapshot before and after repeating suspect work enough times for growth to stand out, then inspect top `compare_to` entries.
- Trace retaining references with `gc.get_referrers(obj)`.
- Never decorate instance methods with `functools.cache`, which retains `self` indefinitely; use `lru_cache(maxsize=...)` on pure functions or cache on instances via `functools.cached_property`.

## Streaming instead of lists

```python
import tracemalloc
from collections.abc import Iterator


def read_numbers(count: int) -> Iterator[int]:
    """Yield integers sequentially."""
    yield from range(count)


def peak_bytes_list() -> int:
    tracemalloc.start()
    total = sum([number * 2 for number in read_numbers(200_000)])
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert total > 0
    return peak


def peak_bytes_stream() -> int:
    tracemalloc.start()
    total = sum(number * 2 for number in read_numbers(200_000))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert total > 0
    return peak


assert peak_bytes_list() > 20 * peak_bytes_stream()
```

- Use generators to hold one item at a time instead of materializing full lists; note generators trade ~10% speed in `sum` for lower peak memory and can be consumed once.
- Iterate over file handles line by line instead of calling `f.read()` or `f.readlines()`.
- Combine streams with `itertools.islice`, `itertools.batched`, and `itertools.chain` without allocating intermediate lists.

## Compact objects with `__slots__`

```python
import sys
from dataclasses import dataclass


@dataclass
class Point:
    x: float
    y: float


@dataclass(slots=True)
class SlimPoint:
    x: float
    y: float


plain = Point(1.0, 2.0)
slim = SlimPoint(1.0, 2.0)

plain_bytes = sys.getsizeof(plain) + sys.getsizeof(plain.__dict__)
slim_bytes = sys.getsizeof(slim)

assert not hasattr(slim, "__dict__")
assert slim_bytes * 3 < plain_bytes
```

- Add `slots=True` on dataclasses instantiated by the millions to drop per-instance `__dict__` overhead, cutting two-field instances from 344 bytes to 48 bytes on Python 3.15.
- Note slotted instances forbid dynamic attributes and do not support `functools.cached_property`.
- Store millions of homogeneous numbers in NumPy arrays or `array.array` for 8 bytes per float with zero per-item Python object overhead.

## Bounded and weak caches

```python
import gc
import weakref
from functools import lru_cache


class Report:
    """Expensive-to-construct report object."""

    def __init__(self, name: str) -> None:
        self.name = name


reports: weakref.WeakValueDictionary[str, Report] = weakref.WeakValueDictionary()


def get_report(name: str) -> Report:
    """Return a shared report while callers hold strong references."""
    report = reports.get(name)
    if report is None:
        report = Report(name)
        reports[name] = report
    return report


first = get_report("q4")
assert get_report("q4") is first

del first
gc.collect()
assert "q4" not in reports


@lru_cache(maxsize=2)
def square(number: int) -> int:
    return number * number


for number in (1, 2, 3):
    square(number)

assert square.cache_info().currsize == 2
```

- Never use unbounded dicts or `functools.cache` over unbounded key spaces.
- Use `lru_cache(maxsize=N)` for bounded eviction, or `weakref.WeakValueDictionary` to share in-use objects without keeping them alive.
- Built-ins such as `list`, `dict`, `int`, and `str` do not support weak references.
