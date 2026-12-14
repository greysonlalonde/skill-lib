---
name: python-async-patterns
description: Python asyncio and async/await patterns for concurrent programs on Python 3.11 to 3.15. Covers TaskGroup, gather, timeouts, cancellation, background tasks, locks, semaphores, rate limits, queues, async context managers and generators, blocking code and threads, HTTP clients, TCP streams, subprocesses, pytest-asyncio, and debugging. Use when writing, reviewing, or debugging async Python code, or when choosing between async, threads, and processes.
---

# Async Python patterns

Write structured, cancel-safe concurrent Python with `asyncio`. Examples target Python 3.11+ unless marked with a later version.

## Choosing async

Async makes waiting cheap for I/O-bound workloads; it does not accelerate CPU computation.

| Workload | Approach |
|---|---|
| High-concurrency network or database I/O | `asyncio` |
| Small sequential scripts | Synchronous code |
| CPU-bound computation | Process pool or Python 3.14+ subinterpreters |
| Blocking sync libraries inside async code | `asyncio.to_thread()` |
| Web APIs with many concurrent connections | Async frameworks such as FastAPI |

## Core rules

- **Run one task per thread between awaits:** tasks yield control only at `await` expressions.
- **Never block the event loop:** offload `time.sleep`, `requests`, blocking file I/O, and CPU loops to async libraries, `asyncio.to_thread`, or process pools.
- **Start the loop once** with `asyncio.run(main())` at the entry point, and fetch the active loop inside coroutines with `asyncio.get_running_loop()`.
- **Keep call chains uniformly async or sync**; synchronous functions cannot await coroutines.
- **Give tasks an owner:** prefer `asyncio.TaskGroup`, or keep strong references to background tasks until completion.
- **Bound network waits** with `asyncio.timeout` and client-level timeouts.
- **Propagate `CancelledError`:** clean up in `finally` and re-raise.
- **Bound concurrency** with semaphores or fixed worker queues rather than spawning unbounded tasks.

## Common mistakes

| Mistake | Result | Fix |
|---|---|---|
| `result = fetch()` without `await` | Coroutine never executes | Add `await fetch()` |
| `time.sleep(1)` in a coroutine | Stalls the event loop | Use `await asyncio.sleep(1)` |
| `requests.get(url)` in a coroutine | Blocks the loop for the request | Use `httpx.AsyncClient` or `asyncio.to_thread` |
| `asyncio.run()` inside async code | Raises `RuntimeError` | `await` the coroutine directly |
| `asyncio.get_event_loop()` outside a coroutine | Raises `RuntimeError` on Python 3.14+ | Use `asyncio.run` or `get_running_loop()` inside coroutines |
| Dropping the `create_task(...)` handle | Garbage collection can destroy the task and drop errors | Use `TaskGroup` or retain a strong reference set |
| `except Exception: pass` around `await` | Silences real bugs | Catch specific exception types |
| Bare `except:` or `except BaseException:` | Swallows cancellation | Catch specific errors and re-raise `CancelledError` |
| Creating an HTTP client per request | Disables connection pooling | Share one `AsyncClient` or `ClientSession` |
| Unbounded tasks per input item | Exhausts memory and floods downstreams | Bound with semaphores or worker queues |
| `asyncio.iscoroutinefunction(fn)` | Deprecated in Python 3.14+ | Use `inspect.iscoroutinefunction(fn)` |
| `async def` with no `await` | Awkward sync function | Change to plain `def` |

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| `TaskGroup`, `gather`, `as_completed`, racing, timeouts, cancellation, shielding, and background tasks | [references/tasks.md](references/tasks.md) |
| Locks, semaphores, rate limiters, events, queues, and batching | [references/coordination.md](references/coordination.md) |
| Async context managers, `AsyncExitStack`, async generators, and `aclosing` | [references/resources.md](references/resources.md) |
| Blocking I/O, process pools, sync-to-async bridges, threads, `ContextVar`, and signal shutdown | [references/blocking-and-threads.md](references/blocking-and-threads.md) |
| `httpx`, `aiohttp`, TCP streams, and subprocesses | [references/network.md](references/network.md) |
| `pytest-asyncio`, `AsyncMock`, debug mode, warnings, and live task inspection | [references/testing-and-debugging.md](references/testing-and-debugging.md) |
