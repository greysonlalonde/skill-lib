# Decorators and async helpers

Preserve callable signatures in decorators with `ParamSpec` and `Concatenate`, support both sync and async functions with overloaded protocols, and write typed async helpers.

## Signature-preserving decorators

```python
import functools
import time
from collections.abc import Callable


def timed[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            name = getattr(fn, "__qualname__", repr(fn))  # Callables might lack __qualname__
            print(f"{name}: {time.perf_counter() - start:.3f}s")

    return wrapper
```

## Decorator factories

Return `Callable[[Callable[P, R]], Callable[P, R]]` from parameterized decorators such as `@retry(attempts=3)`. Type parameters appearing only inside one returned `Callable` bind to that returned callable rather than the factory call, so checkers solve them when callers apply the decorator.

```python
import functools
from collections.abc import Callable


def retry[**P, R](*, attempts: int = 3) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorate(fn: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            for i in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except Exception:
                    if i == attempts - 1:
                        raise
            raise AssertionError("unreachable")

        return wrapper

    return decorate
```

## Adding and removing parameters with `Concatenate`

```python
from collections.abc import Callable
from typing import Concatenate


class Context: ...


def with_context[**P, R](fn: Callable[Concatenate[Context, P], R]) -> Callable[P, R]:
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(Context(), *args, **kwargs)

    return wrapper
```

`Concatenate` adds or removes positional parameters at the front only. Python typing cannot express keyword-only parameter injection, so design injected arguments as positional.

## Sync and async decorators

`Callable` cannot express an overloaded decorator. Return a `Protocol` with an overloaded generic `__call__`, placing the async overload first because an async function matches `Callable[P, R]` with a coroutine `R`.

```python
import asyncio
import functools
import inspect
from collections.abc import Callable, Coroutine
from typing import Any, Protocol, overload


class RetryDecorator(Protocol):
    @overload
    def __call__[**P, R](
        self, fn: Callable[P, Coroutine[Any, Any, R]], /
    ) -> Callable[P, Coroutine[Any, Any, R]]: ...
    @overload
    def __call__[**P, R](self, fn: Callable[P, R], /) -> Callable[P, R]: ...


def retry(*, attempts: int = 3, delay: float = 0.0) -> RetryDecorator:
    @overload
    def decorate[**P, R](
        fn: Callable[P, Coroutine[Any, Any, R]], /
    ) -> Callable[P, Coroutine[Any, Any, R]]: ...
    @overload
    def decorate[**P, R](fn: Callable[P, R], /) -> Callable[P, R]: ...
    def decorate[**P](fn: Callable[P, Any], /) -> Callable[P, Any]:
        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:  # noqa: ANN401 - overloads give callers the real type
                for i in range(attempts):
                    try:
                        return await fn(*args, **kwargs)
                    except Exception:
                        if i == attempts - 1:
                            raise
                        await asyncio.sleep(delay)

            return async_wrapper

        @functools.wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:  # noqa: ANN401 - overloads give callers the real type
            for i in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except Exception:
                    if i == attempts - 1:
                        raise
            raise AssertionError("unreachable")

        return wrapper

    return decorate


@retry(attempts=2)
def add(a: int, b: int) -> int:
    return a + b


@retry(attempts=2)
async def fetch(url: str) -> bytes:
    return url.encode()


async def main() -> None:
    total: int = add(1, 2)
    body: bytes = await fetch("https://example.com")
    print(total, body)
```

`Any` appears only inside the private implementation and in `Coroutine[Any, Any, R]` for unused send and yield types, keeping public caller signatures exact.

## Async helpers

Accept `Awaitable[T]` in parameters so callers can pass coroutines, tasks, or futures, and return concrete types.

```python
import asyncio
from collections.abc import Awaitable, Callable, Iterable


async def gather_limited[T](aws: Iterable[Awaitable[T]], limit: int) -> list[T]:
    sem = asyncio.Semaphore(limit)

    async def run(aw: Awaitable[T]) -> T:
        async with sem:
            return await aw

    return list(await asyncio.gather(*(run(aw) for aw in aws)))


async def with_timeout[T](aw: Awaitable[T], seconds: float, default: T) -> T:
    try:
        return await asyncio.wait_for(aw, seconds)
    except TimeoutError:
        return default


async def amap[T, U](fn: Callable[[T], Awaitable[U]], xs: Iterable[T], limit: int = 8) -> list[U]:
    return await gather_limited((fn(x) for x in xs), limit)
```

Heterogeneous gather returning `tuple[int, str]` from differently typed awaitables cannot be typed generically for N arguments because Python typing cannot map over `TypeVarTuple`. Typeshed types `asyncio.gather` with fixed-arity overloads; write fixed-arity overloads when needed, or have callers use `asyncio.gather` directly.
