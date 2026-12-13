# Locks, limits, events, and queues

Coordinate shared state, cap concurrency and request rates, signal lifecycle transitions, and process streams through bounded queues.

## Locks

Tasks yield only at `await`, so code without an `await` between reading and writing needs no lock. Guard multi-step read-await-write sequences with `asyncio.Lock`.

```python
import asyncio


class Counter:
    """Async-safe counter guarded across awaits."""

    def __init__(self) -> None:
        self.value = 0
        self._lock = asyncio.Lock()

    async def increment(self) -> None:
        """Read, yield, and increment under lock."""
        async with self._lock:
            current = self.value
            await asyncio.sleep(0)
            self.value = current + 1


async def main() -> int:
    counter = Counter()
    async with asyncio.TaskGroup() as tg:
        for _ in range(50):
            tg.create_task(counter.increment())
    return counter.value


assert asyncio.run(main()) == 50
```

- Use `asyncio.Lock` within one event loop and `threading.Lock` for cross-thread state.
- Keep critical sections brief; never hold locks across unbounded network waits.
- Avoid re-entering `asyncio.Lock` from the same task, which deadlocks.
- Instantiate locks inside the running event loop rather than at module import time when code runs across multiple loops.

## Limiting concurrency

Share one `asyncio.Semaphore` across callers to cap in-flight operations:

```python
import asyncio

running = 0
peak = 0


async def call_api(item: int, limit: asyncio.Semaphore) -> int:
    """Run an API call under the shared semaphore."""
    global running, peak
    async with limit:
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return item * 2


async def main() -> list[int]:
    limit = asyncio.Semaphore(3)
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(call_api(i, limit)) for i in range(10)]
    return [task.result() for task in tasks]


assert asyncio.run(main()) == [i * 2 for i in range(10)]
assert peak == 3
```

- For large or unbounded inputs, use a bounded `asyncio.Queue` with fixed workers rather than spawning one task per item behind a semaphore.
- Combine a semaphore with a rate limiter when downstream services cap both concurrency and requests per second.

## Limiting rate

Space request starts with a monotonic clock to enforce calls per second:

```python
import asyncio
import time


class RateLimiter:
    """Rate limiter pacing callers to a fixed interval."""

    def __init__(self, per_second: float) -> None:
        self._interval = 1 / per_second
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        """Wait until the next available rate-limit slot."""
        async with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next - now)
            self._next = max(now, self._next) + self._interval
        await asyncio.sleep(delay)


async def main() -> float:
    limiter = RateLimiter(per_second=100)
    start = time.monotonic()

    async def call() -> None:
        await limiter.wait()

    async with asyncio.TaskGroup() as tg:
        for _ in range(11):
            tg.create_task(call())
    return time.monotonic() - start


assert asyncio.run(main()) >= 0.1
```

## Events

Use `asyncio.Event` for one-way readiness and shutdown signals; `set()` wakes waiting tasks until `clear()`. Prefer events or queues over `asyncio.Condition` unless waiting on complex state predicates.

```python
import asyncio


async def serve(ready: asyncio.Event, stop: asyncio.Event) -> str:
    """Signal readiness, then wait for `stop`."""
    await asyncio.sleep(0.01)
    ready.set()
    await stop.wait()
    return "stopped"


async def main() -> str:
    ready, stop = asyncio.Event(), asyncio.Event()
    async with asyncio.TaskGroup() as tg:
        server = tg.create_task(serve(ready, stop))
        await ready.wait()
        stop.set()
    return server.result()


assert asyncio.run(main()) == "stopped"
```

## Queues

Pair a bounded `asyncio.Queue(maxsize=...)` with fixed worker tasks to cap both memory and concurrency:

```python
import asyncio


async def produce(queue: asyncio.Queue[int], count: int) -> None:
    """Enqueue `count` items and shut down the queue."""
    for item in range(count):
        await queue.put(item)
    queue.shutdown()


async def work(queue: asyncio.Queue[int], results: list[int]) -> None:
    """Consume items until the queue closes and empties."""
    while True:
        try:
            item = await queue.get()
        except asyncio.QueueShutDown:
            return
        await asyncio.sleep(0.001)
        results.append(item * 2)
        queue.task_done()


async def main() -> list[int]:
    queue: asyncio.Queue[int] = asyncio.Queue(maxsize=5)
    results: list[int] = []
    async with asyncio.TaskGroup() as tg:
        tg.create_task(produce(queue, 20))
        for _ in range(3):
            tg.create_task(work(queue, results))
    return sorted(results)


assert asyncio.run(main()) == [i * 2 for i in range(20)]
```

- Set `maxsize` for backpressure so fast producers block instead of exhausting memory.
- On Python 3.13+, use `queue.shutdown()` to drain queued items cleanly or `queue.shutdown(immediate=True)` to drop remaining items; below 3.13, push one `None` sentinel per worker.
- Call `queue.task_done()` per processed item when callers wait on `queue.join()`.
- `asyncio.Queue` is not thread-safe; enqueue from other threads via `loop.call_soon_threadsafe(queue.put_nowait, item)`.

## Batches

Use `itertools.batched` on Python 3.12+ when downstream APIs accept batches or when checkpointing between groups. Batches wait for their slowest item, so semaphores or worker queues finish faster for independent calls.

```python
import asyncio
from itertools import batched


async def process(item: str) -> str:
    """Uppercase one item asynchronously."""
    await asyncio.sleep(0.001)
    return item.upper()


async def process_in_batches(items: list[str], size: int) -> list[str]:
    """Process items concurrently in fixed-size batches."""
    done: list[str] = []
    for batch in batched(items, size):
        async with asyncio.TaskGroup() as tg:
            tasks = [tg.create_task(process(item)) for item in batch]
        done.extend(task.result() for task in tasks)
    return done


assert asyncio.run(process_in_batches(["a", "b", "c"], 2)) == ["A", "B", "C"]
```
