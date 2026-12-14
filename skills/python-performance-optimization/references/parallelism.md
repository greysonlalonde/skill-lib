# Parallelism

Scale CPU-bound Python work across cores with processes, subinterpreters, or free-threaded builds, and overlap blocking I/O with threads or `asyncio`.

## Choosing an approach

| Workload | Approach |
|---|---|
| CPU-bound Python code | `ProcessPoolExecutor`, or `InterpreterPoolExecutor` on 3.14+ |
| CPU-bound NumPy or C extensions | Verify whether the library parallelizes internally before adding workers |
| High-concurrency network or database I/O | `asyncio` |
| Blocking sync libraries with modest concurrency | `ThreadPoolExecutor` |
| CPU-bound Python on free-threaded builds | `ThreadPoolExecutor` |

On GIL builds, threads speed up waiting rather than Python computation.

## Processes

```python
import time
from concurrent.futures import ProcessPoolExecutor


def count_primes(limit: int) -> int:
    """Count prime numbers below `limit`."""
    return sum(all(n % d for d in range(2, int(n**0.5) + 1)) for n in range(2, limit))


def main() -> None:
    limits = [60_000] * 4

    start = time.perf_counter()
    serial = [count_primes(limit) for limit in limits]
    serial_time = time.perf_counter() - start

    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        parallel = list(pool.map(count_primes, limits))
    parallel_time = time.perf_counter() - start

    assert serial == parallel
    print(f"serial {serial_time:.2f}s, parallel {parallel_time:.2f}s")


if __name__ == "__main__":
    main()
```

- Guard pool creation with `if __name__ == "__main__":` so spawned workers do not recursively spawn pools.
- Define target functions at module level with picklable arguments and return values.
- Since Python 3.14, Linux defaults to `forkserver` while macOS and Windows use `spawn`, so parent globals do not carry into workers.
- Reuse pools across batches because process startup takes tens of milliseconds, and pass `chunksize` to `pool.map` when dispatching many small items.

## Subinterpreters

On Python 3.14+, `InterpreterPoolExecutor` runs isolated per-interpreter GILs inside one process:

```python
from concurrent.futures import InterpreterPoolExecutor


def count_primes(limit: int) -> int:
    """Count prime numbers below `limit`."""
    return sum(all(n % d for d in range(2, int(n**0.5) + 1)) for n in range(2, limit))


if __name__ == "__main__":
    with InterpreterPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(count_primes, [20_000] * 4))
    assert results == [2262] * 4
```

- Uses the same API as `ProcessPoolExecutor` with faster startup and lower memory overhead, while copying arguments and results across interpreters.
- Verify C extension compatibility first, because extensions must support isolated subinterpreters before importing inside workers.

## Free-threaded Python

Install GIL-free builds such as `python3.14t` or `python3.15t` via `uv python install 3.14t`:

```python
import sys
import sysconfig

free_threaded_build = bool(sysconfig.get_config_var("Py_GIL_DISABLED"))
gil_enabled = sys._is_gil_enabled()

assert isinstance(free_threaded_build, bool)
assert gil_enabled or free_threaded_build
```

- Plain threads execute Python code across multiple cores, with slight single-threaded overhead compared to GIL builds.
- Importing an incompatible C extension re-enables the GIL with a warning; verify at runtime with `sys._is_gil_enabled()`.
- Guard shared mutable state explicitly with locks instead of relying on the GIL.

## Threads for blocking I/O

```python
import time
from concurrent.futures import ThreadPoolExecutor


def fetch(delay: float) -> float:
    """Simulate a blocking network call."""
    time.sleep(delay)
    return delay


start = time.perf_counter()
with ThreadPoolExecutor(max_workers=8) as pool:
    results = list(pool.map(fetch, [0.1] * 8))
elapsed = time.perf_counter() - start

assert results == [0.1] * 8
assert elapsed < 0.5
```

- Blocking I/O releases the GIL, letting threads overlap tens of synchronous calls; switch to `asyncio` for hundreds or thousands of concurrent connections.
- Synchronize shared mutable data across threads with `threading.Lock`.
- Use `pool.map` for input-ordered results or `concurrent.futures.as_completed` to process completions as they finish.

## Parallelism overhead

- **Startup:** Pools take milliseconds to initialize, making serial loops faster on tiny jobs.
- **Serialization:** Avoid pickling huge objects to workers; pass file paths or index ranges so workers load their own slices.
- **Amdahl's law:** Serial bottlenecks cap speedup; with 20% serial work, four workers cap at 2.5x and infinite workers cap at 5x.
- **Memory and core limits:** Size CPU pools using `os.process_cpu_count()`; oversubscribing cores or nesting pools around multi-threaded BLAS degrades throughput.
