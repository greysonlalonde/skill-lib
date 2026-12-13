# Tasks, timeouts, and cancellation

Run coroutines concurrently, collect results as they finish, bound waits with timeouts, propagate cancellation, and manage background tasks.

## `TaskGroup`

Default to `asyncio.TaskGroup` for structured concurrency: the block waits until spawned tasks finish, cancels remaining tasks on failure, and raises an `ExceptionGroup`.

```python
import asyncio


async def fetch_user(user_id: int) -> dict[str, int | str]:
    """Fetch one user record."""
    await asyncio.sleep(0.01)
    return {"id": user_id, "name": f"User {user_id}"}


async def fetch_users(user_ids: list[int]) -> list[dict[str, int | str]]:
    """Fetch users concurrently, cancelling remaining tasks on first failure."""
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(fetch_user(uid)) for uid in user_ids]
    return [task.result() for task in tasks]


users = asyncio.run(fetch_users([1, 2, 3]))
assert [user["id"] for user in users] == [1, 2, 3]
```

Catch group errors with `except*`, because plain `except ValueError` does not match `ExceptionGroup`. Assign results to a variable instead of using `return`, `break`, or `continue` inside `except*`, which raises `SyntaxError`.

```python
import asyncio


async def fail(message: str) -> None:
    """Raise ValueError after a short delay."""
    await asyncio.sleep(0.01)
    raise ValueError(message)


async def main() -> int:
    failures = 0
    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(fail("a"))
            tg.create_task(fail("b"))
    except* ValueError as group:
        failures = len(group.exceptions)
    return failures


assert asyncio.run(main()) == 2
```

## Stopping a group early

On Python 3.15+, call `tg.cancel()` to cancel active tasks and exit the `TaskGroup` without raising an exception:

```python
import asyncio


async def search(source: str, delay: float) -> str:
    """Query one source after `delay` seconds."""
    await asyncio.sleep(delay)
    return source


async def first_answer() -> str:
    """Return fastest source and cancel remaining searches."""
    answer = ""

    async def run(tg: asyncio.TaskGroup, source: str, delay: float) -> None:
        nonlocal answer
        answer = await search(source, delay)
        tg.cancel()

    async with asyncio.TaskGroup() as tg:
        tg.create_task(run(tg, "slow", 5))
        tg.create_task(run(tg, "fast", 0.01))
    return answer


assert asyncio.run(first_answer()) == "fast"
```

Below Python 3.15, use `asyncio.wait` with `FIRST_COMPLETED` as shown below.

## `gather`

Use `asyncio.gather(..., return_exceptions=True)` when independent results matter individually and one failure must not cancel sibling tasks.

```python
import asyncio


async def load(item_id: int) -> int:
    """Load one item, failing on multiples of 3."""
    await asyncio.sleep(0.01)
    if item_id % 3 == 0:
        raise ValueError(f"item {item_id} failed")
    return item_id


async def load_all(item_ids: list[int]) -> tuple[list[int], list[BaseException]]:
    """Load items concurrently and separate successes from failures."""
    results = await asyncio.gather(*(load(i) for i in item_ids), return_exceptions=True)
    loaded = [r for r in results if not isinstance(r, BaseException)]
    failed = [r for r in results if isinstance(r, BaseException)]
    return loaded, failed


loaded, failed = asyncio.run(load_all([1, 2, 3, 4]))
assert loaded == [1, 2, 4]
assert len(failed) == 1
```

- Without `return_exceptions=True`, `gather` raises the first exception while **leaving sibling coroutines running**, losing their later errors.
- With `return_exceptions=True`, inspect returned items for `BaseException` and re-raise `CancelledError` when the caller cancels.
- Prefer `TaskGroup` when one failure invalidates sibling work.

## Results as they finish

```python
import asyncio


async def job(delay: float) -> float:
    """Sleep for `delay` seconds and return it."""
    await asyncio.sleep(delay)
    return delay


async def main() -> list[float]:
    tasks = [asyncio.create_task(job(d)) for d in (0.03, 0.01, 0.02)]
    finished = []
    async for task in asyncio.as_completed(tasks):
        finished.append(task.result())
    return finished


assert asyncio.run(main()) == [0.01, 0.02, 0.03]
```

- On Python 3.13+, `async for task in asyncio.as_completed(tasks)` yields the original `Task` objects.
- Below Python 3.13, iterate with `for next_done in asyncio.as_completed(tasks):` and `await next_done`.
- `as_completed(tasks, timeout=5)` raises `TimeoutError` without cancelling pending tasks.

## First result wins

```python
import asyncio


async def search(source: str, delay: float) -> str:
    """Query one source after `delay` seconds."""
    await asyncio.sleep(delay)
    return source


async def first_answer() -> str:
    """Return fastest source and cancel pending tasks."""
    tasks = {asyncio.create_task(search("slow", 5)), asyncio.create_task(search("fast", 0.01))}
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    return done.pop().result()


assert asyncio.run(first_answer()) == "fast"
```

Pass `Task` objects rather than raw coroutines to `asyncio.wait`, then cancel and await `pending` tasks so cleanup finishes.

## Timeouts

```python
import asyncio


async def slow() -> str:
    """Simulate a slow operation."""
    await asyncio.sleep(5)
    return "done"


async def with_limit() -> str:
    """Run `slow` with a 50 ms timeout."""
    try:
        async with asyncio.timeout(0.05):
            return await slow()
    except TimeoutError:
        return "timed out"


assert asyncio.run(with_limit()) == "timed out"
```

- Use one `asyncio.timeout(seconds)` block across multiple awaits and catch built-in `TimeoutError` outside the block; code inside sees `CancelledError`.
- Pass a loop-clock deadline from `asyncio.get_running_loop().time()` to `asyncio.timeout_at(when)` to share a single budget down a call chain, or create an unbounded `asyncio.timeout(None)` and adjust it later with `cm.reschedule(when)`.
- Configure client-level timeouts on HTTP and database clients alongside `asyncio.timeout`.
- Timeouts cancel coroutines, while blocking code in worker threads runs to completion.

## Cancellation

`task.cancel()` injects `CancelledError` at the task's next `await`.

```python
import asyncio

events: list[str] = []


async def worker() -> None:
    """Run until cancelled, then record cleanup."""
    try:
        while True:
            await asyncio.sleep(0.01)
    except asyncio.CancelledError:
        events.append("cleanup")
        raise
    finally:
        events.append("closed")


async def main() -> bool:
    task = asyncio.create_task(worker())
    await asyncio.sleep(0.03)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    return task.cancelled()


assert asyncio.run(main())
assert events == ["cleanup", "closed"]
```

- **Re-raise `CancelledError`**, because `TaskGroup` and `asyncio.timeout` depend on it.
- Because `CancelledError` subclasses `BaseException`, `except Exception` lets it pass while bare `except:` swallows it.
- Place cleanup in `finally` or `async with`, insert `await asyncio.sleep(0)` in long loops so tasks can cancel, and `await` tasks after calling `task.cancel()`.

## Shielding critical work

```python
import asyncio

saved: list[str] = []


async def save(record: str) -> None:
    """Persist one record atomically."""
    await asyncio.sleep(0.05)
    saved.append(record)


async def handler(record: str) -> None:
    """Save `record` even if the caller cancels."""
    task = asyncio.create_task(save(record))
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


async def main() -> None:
    task = asyncio.create_task(handler("r1"))
    await asyncio.sleep(0.01)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


asyncio.run(main())
assert saved == ["r1"]
```

- `asyncio.shield` protects the inner task while raising `CancelledError` to the outer `await`; retain the inner `task` reference and await it before re-raising when completion is required.
- Shield only short, critical steps to avoid delaying shutdown.

## Background tasks

The event loop holds only weak references to tasks; retain strong references in a set until completion:

```python
import asyncio

background_tasks: set[asyncio.Task[None]] = set()


async def log_event(name: str) -> None:
    """Write one event."""
    await asyncio.sleep(0)


def start_logging(name: str) -> None:
    """Schedule `log_event` in the background."""
    task = asyncio.create_task(log_event(name))
    background_tasks.add(task)
    task.add_done_callback(background_tasks.discard)
```

- Retrieve and log unhandled background failures in a done callback via `task.exception()`, and await remaining tasks in `background_tasks` at shutdown.
- Prefer a long-lived `TaskGroup` whenever a parent scope owns the task lifetime.
