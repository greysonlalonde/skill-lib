# Blocking code, threads, and processes

Run blocking or CPU-bound code off the event loop, bridge sync and async callers, and handle shutdown signals cleanly.

## Blocking calls with to_thread

One blocking call stalls the event loop. Offload blocking calls to a thread.

```python
import asyncio
import time
from pathlib import Path


def slow_checksum(data: bytes) -> int:
    """Simulate a blocking sync library call."""
    time.sleep(0.05)
    return sum(data)


async def main() -> tuple[int, str]:
    checksum, text = await asyncio.gather(
        asyncio.to_thread(slow_checksum, b"abc"),
        asyncio.to_thread(Path(__file__).read_text, encoding="utf-8"),
    )
    return checksum, text[:6]


assert asyncio.run(main()) == (294, "import")
```

- Use `asyncio.to_thread` for sync libraries, file I/O, and DNS lookups with `socket`.
- Blocking calls include `time.sleep`, `requests`, `open().read()`, `subprocess.run`, and sync database drivers.
- The default thread pool is small, so bursts of `to_thread` calls queue behind it. Use an async library for frequent calls.
- Threads cannot be cancelled. On timeout, `await` ends while the thread runs to completion.
- On GIL builds, threads do not speed up pure-Python CPU work.

## CPU-bound work with a process pool

```python
import asyncio
from concurrent.futures import ProcessPoolExecutor


def count_primes(limit: int) -> int:
    """Count primes below limit."""
    return sum(all(n % d for d in range(2, int(n**0.5) + 1)) for n in range(2, limit))


async def main() -> list[int]:
    loop = asyncio.get_running_loop()
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs = [loop.run_in_executor(pool, count_primes, limit) for limit in (1000, 2000)]
        return await asyncio.gather(*jobs)


if __name__ == "__main__":
    assert asyncio.run(main()) == [168, 303]
```

- Create one pool for the program and reuse it instead of paying process startup cost on repeated calls.
- Define worker functions at module level so functions and arguments remain picklable.
- Guard entry points with `if __name__ == "__main__":` because worker processes re-import the module.
- `run_in_executor` accepts positional arguments only. Wrap keyword arguments with `functools.partial`.
- Python 3.14+ provides `concurrent.futures.InterpreterPoolExecutor` to run work in subinterpreters inside one process.

## Calling async code from sync code

```python
import asyncio


async def fetch_total() -> int:
    """Sum two concurrently fetched values."""
    a, b = await asyncio.gather(asyncio.sleep(0.01, 1), asyncio.sleep(0.01, 2))
    return a + b


def main() -> int:
    """Run the program entry point."""
    return asyncio.run(fetch_total())


assert main() == 3
```

- Call `asyncio.run` once at the entry point to create a loop, run the coroutine, and close the loop.
- **`asyncio.run` raises `RuntimeError` when a loop is running** in the current thread. Inside async code, `await` the coroutine.
- Sync functions called from async code cannot wait for coroutines. Make the caller chain async or split the function.
- Use `asyncio.Runner` to run multiple coroutines on one loop from sync code, such as scripts or test harnesses:

```python
import asyncio


async def step(value: int) -> int:
    """Double value."""
    await asyncio.sleep(0)
    return value * 2


with asyncio.Runner() as runner:
    first = runner.run(step(1))
    second = runner.run(step(first))

assert second == 4
```

## Calling the loop from another thread

Event loop methods and asyncio objects are not thread-safe. Submit coroutines from other threads with `run_coroutine_threadsafe`.

```python
import asyncio


async def double(value: int) -> int:
    """Double value on the event loop."""
    await asyncio.sleep(0)
    return value * 2


def worker_thread(loop: asyncio.AbstractEventLoop) -> int:
    """Request a result from the event loop from a worker thread."""
    future = asyncio.run_coroutine_threadsafe(double(21), loop)
    return future.result(timeout=1)


async def main() -> int:
    loop = asyncio.get_running_loop()
    return await asyncio.to_thread(worker_thread, loop)


assert asyncio.run(main()) == 42
```

- `future.result()` blocks the calling thread. Never call it on the loop thread, or the loop deadlocks waiting for itself.
- Schedule plain callbacks on the loop with `loop.call_soon_threadsafe(fn)`.

## Context variables

Use `ContextVar` to carry values such as request IDs across awaits without passing extra parameters.

```python
import asyncio
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")


def blocking_lookup() -> str:
    """Read the caller's request ID from a worker thread."""
    return request_id.get()


async def handle(rid: str) -> tuple[str, str]:
    """Handle one request."""
    request_id.set(rid)
    await asyncio.sleep(0)
    return request_id.get(), await asyncio.to_thread(blocking_lookup)


async def main() -> list[tuple[str, str]]:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(handle(rid)) for rid in ("a", "b")]
    return [task.result() for task in tasks]


assert asyncio.run(main()) == [("a", "a"), ("b", "b")]
```

- Tasks inherit a copy of the context at creation. Values set inside a task do not leak to parents or siblings.
- `asyncio.to_thread` copies the context into the worker thread. `loop.run_in_executor` does not.
- Use `ContextVar` instead of globals or `threading.local` for per-request state in async code.

## Shutting down on a signal

```python
import asyncio
import os
import signal


async def serve(stop: asyncio.Event, log: list[str]) -> None:
    """Run until signaled to stop, then clean up."""
    try:
        await stop.wait()
    finally:
        log.append("closed")


async def main() -> list[str]:
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    log: list[str] = []
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stop.set)
    async with asyncio.TaskGroup() as tg:
        tg.create_task(serve(stop, log))
        loop.call_later(0.01, os.kill, os.getpid(), signal.SIGTERM)
    return log


assert asyncio.run(main()) == ["closed"]
```

- Signal handlers set an event. Tasks wait on the event and finish cleanup.
- Bound shutdown with `asyncio.timeout`, then cancel remaining tasks.
- `loop.add_signal_handler` works on Unix only. On Windows, catch `KeyboardInterrupt` around `asyncio.run`.
- Without a signal handler, Ctrl-C cancels the main task, and `finally` and `async with` cleanup blocks run.
