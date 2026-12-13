# Async context managers and iterators

Manage async resources with `async with` and `AsyncExitStack`, and stream data safely with async generators and `aclosing`.

## Function-based context managers

```python
import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

log: list[str] = []


@asynccontextmanager
async def connect(dsn: str) -> AsyncGenerator[dict[str, str]]:
    """Open a connection and close it on block exit."""
    log.append("open")
    await asyncio.sleep(0)
    try:
        yield {"dsn": dsn}
    finally:
        await asyncio.sleep(0)
        log.append("close")


async def main() -> str:
    async with connect("postgresql://localhost") as conn:
        return conn["dsn"]


assert asyncio.run(main()) == "postgresql://localhost"
assert log == ["open", "close"]
```

- Yield once and place cleanup in `finally` so teardown executes on errors and cancellation.
- Keep async cleanup short because awaited teardown calls can be cancelled.

## Class-based context managers

Use a class when resources expose state and methods beyond open and close. Return `Self` from `__aenter__` to preserve subclass types, and return `None` from `__aexit__` unless intentionally suppressing exceptions.

```python
import asyncio
from types import TracebackType
from typing import Self


class Connection:
    """Async database connection usable with `async with`."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self.is_open = False

    async def __aenter__(self) -> Self:
        await asyncio.sleep(0)
        self.is_open = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await asyncio.sleep(0)
        self.is_open = False

    async def fetch(self, query: str) -> list[str]:
        """Execute a query on the open connection."""
        if not self.is_open:
            raise RuntimeError("connection is closed")
        await asyncio.sleep(0)
        return [query]


async def main() -> tuple[list[str], bool]:
    async with Connection("postgresql://localhost") as conn:
        rows = await conn.fetch("select 1")
    return rows, conn.is_open


assert asyncio.run(main()) == (["select 1"], False)
```

## Dynamic resource stacks

Use `contextlib.AsyncExitStack` to close a runtime-determined set of async resources in reverse order; long-lived objects can store an `AsyncExitStack` and call `await stack.aclose()` during teardown.

```python
import asyncio
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

closed: list[str] = []


@asynccontextmanager
async def open_client(name: str) -> AsyncGenerator[str]:
    """Open one named client."""
    try:
        yield name
    finally:
        closed.append(name)


async def main(names: list[str]) -> list[str]:
    async with AsyncExitStack() as stack:
        return [await stack.enter_async_context(open_client(name)) for name in names]


assert asyncio.run(main(["a", "b", "c"])) == ["a", "b", "c"]
assert closed == ["c", "b", "a"]
```

## Async generators

```python
import asyncio
from collections.abc import AsyncGenerator


async def fetch_pages(url: str, max_pages: int) -> AsyncGenerator[list[str]]:
    """Yield one page of items at a time."""
    for page in range(1, max_pages + 1):
        await asyncio.sleep(0)
        yield [f"{url}?page={page}#item{i}" for i in range(2)]


async def main() -> int:
    total = 0
    async for items in fetch_pages("https://api.example.com/items", 3):
        total += len(items)
    return total


assert asyncio.run(main()) == 6
```

- Annotate async generators as `AsyncGenerator[T]` on Python 3.13+, or `AsyncGenerator[T, None]` below 3.13. Avoid `AsyncIterator[T]` on `@asynccontextmanager` functions, which `ty` flags as deprecated and `aclosing` rejects.
- `[x async for x in source]` awaits items sequentially; generators fetch lazily on demand, applying natural backpressure.

## Closing generators early

Breaking out of `async for` leaves async generators suspended until garbage collection. Wrap resource-holding async generators in `contextlib.aclosing` so `finally` runs deterministically on early exit:

```python
import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing

events: list[str] = []


async def stream() -> AsyncGenerator[int]:
    """Yield integers and release resources on close."""
    try:
        for number in range(100):
            await asyncio.sleep(0)
            yield number
    finally:
        events.append("released")


async def main() -> int:
    last = -1
    async with aclosing(stream()) as numbers:
        async for number in numbers:
            last = number
            if number == 2:
                break
    events.append("after loop")
    return last


assert asyncio.run(main()) == 2
assert events == ["released", "after loop"]
```

## Async iterator classes

Write an async iterator class when callers inspect state or call extra methods. Define `__aiter__` as a synchronous method returning `Self`, and define `__anext__` as `async def` raising `StopAsyncIteration` when exhausted.

```python
import asyncio
from typing import Self


class Countdown:
    """Async iterator counting down to zero."""

    def __init__(self, start: int) -> None:
        self.remaining = start

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> int:
        if self.remaining == 0:
            raise StopAsyncIteration
        await asyncio.sleep(0)
        self.remaining -= 1
        return self.remaining


async def main() -> list[int]:
    return [number async for number in Countdown(3)]


assert asyncio.run(main()) == [2, 1, 0]
```
