# Testing and debugging async code

Write async tests with `pytest-asyncio` 1.5, enable debug mode, and inspect pending tasks in running programs.

## Async tests

```toml
[tool.pytest]
asyncio_mode = "strict"
asyncio_default_fixture_loop_scope = "function"
```

```python
import asyncio

import pytest


async def fetch_data(key: str) -> dict[str, str]:
    """Fetch one record."""
    await asyncio.sleep(0)
    return {"key": key}


@pytest.mark.asyncio
async def test_fetch_data() -> None:
    assert await fetch_data("a") == {"key": "a"}
```

- In `strict` mode, the default, mark async tests with `@pytest.mark.asyncio`. Unmarked async tests fail without running their bodies.
- `asyncio_mode = "auto"` runs `async def` tests without markers.
- Tests get separate event loops by default. Share a loop across a module with `pytestmark = pytest.mark.asyncio(loop_scope="module")`.
- Never call `asyncio.run` inside async tests because an event loop is running.

## Async fixtures

```python
import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio


class Client:
    """Client stand-in with async setup and teardown."""

    def __init__(self) -> None:
        self.is_open = False

    async def open(self) -> None:
        """Open client."""
        await asyncio.sleep(0)
        self.is_open = True

    async def close(self) -> None:
        """Close client."""
        await asyncio.sleep(0)
        self.is_open = False


@pytest_asyncio.fixture
async def client() -> AsyncIterator[Client]:
    """Yield an open client and close it after the test."""
    instance = Client()
    await instance.open()
    yield instance
    await instance.close()


@pytest.mark.asyncio
async def test_client_is_open(client: Client) -> None:
    assert client.is_open
```

- In `strict` mode, decorate async fixtures with `@pytest_asyncio.fixture`. Plain `@pytest.fixture` on an `async def` fails during setup in pytest 9.
- Share loop scopes between fixtures and tests. Session-scoped async fixtures require `loop_scope="session"` on both the fixture and the tests.

## Testing timeouts and cancellation

```python
import asyncio

import pytest


async def slow() -> None:
    """Simulate a slow operation."""
    await asyncio.sleep(10)


@pytest.mark.asyncio
async def test_times_out() -> None:
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.01):
            await slow()


@pytest.mark.asyncio
async def test_cleanup_runs_on_cancel() -> None:
    cleaned = []

    async def worker() -> None:
        try:
            await asyncio.sleep(10)
        finally:
            cleaned.append(True)

    task = asyncio.create_task(worker())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cleaned == [True]
```

- Keep real delays out of tests. Use short timeouts, events, and `await asyncio.sleep(0)` to let another task advance one step.
- Wrap tests that can hang in `asyncio.timeout`, or enforce a suite-wide limit with `pytest-timeout`.

## Mocking coroutines

```python
from unittest.mock import AsyncMock

import pytest


async def notify(sender: AsyncMock, user: str) -> bool:
    """Send a notice and return whether delivery succeeded."""
    response: str = await sender.send(user, "hello")
    return response == "ok"


@pytest.mark.asyncio
async def test_notify() -> None:
    sender = AsyncMock()
    sender.send.return_value = "ok"
    assert await notify(sender, "ada")
    sender.send.assert_awaited_once_with("ada", "hello")
```

- `AsyncMock` methods return awaitables. Plain `Mock` methods return non-awaitable values.
- Assert calls with `assert_awaited_once_with`. `assert_called_once_with` passes even when coroutines are never awaited.
- For HTTP clients, prefer library test transports such as `httpx.MockTransport`.

## Debug mode

Enable debug mode during development and tests:

```bash
PYTHONASYNCIODEBUG=1 python app.py
python -X dev app.py
pytest --asyncio-debug
```

Or pass `debug=True` to `asyncio.run(main(), debug=True)`. Debug mode enables these checks:

- Log callbacks or task steps that block the loop longer than 100 ms. Adjust the threshold with `loop.slow_callback_duration`.
- Raise errors when non-thread-safe loop methods run from other threads.
- Record coroutine creation sites so unawaited coroutine warnings include line numbers.

Set the `asyncio` logger to `DEBUG` and pass `-W default` to surface `ResourceWarning` messages for unclosed transports and sessions.

## Warnings and errors

| Message | Cause | Fix |
|---|---|---|
| `coroutine '...' was never awaited` | Coroutine called without `await` | Add `await`, or pass it to `create_task` |
| `Task was destroyed but it is pending!` | Task lost its last reference, or loop closed first | Keep a reference and await it before exit |
| `Task exception was never retrieved` | Task failed and nothing awaited it | Await the task or log in a done callback |
| `Unclosed client session` | Client was not closed | Use `async with`, or close at shutdown |
| `RuntimeError: asyncio.run() cannot be called from a running event loop` | `asyncio.run` called inside async code | `await` the coroutine |
| `RuntimeError: ... attached to a different loop` | Object created under one loop used in another | Create it inside the loop that uses it |
| `RuntimeError: There is no current event loop` | `asyncio.get_event_loop()` called with no loop, Python 3.14+ | Use `asyncio.run`, or `get_running_loop()` inside a coroutine |

## Inspecting running programs

Python 3.14+:

```bash
python -m asyncio ps PID       # table of pending tasks
python -m asyncio pstree PID   # tree of which task awaits which
```

From inside a program:

```python
import asyncio


async def inner() -> str:
    """Return the await chain leading here."""
    return asyncio.format_call_graph()


async def main() -> str:
    async with asyncio.TaskGroup() as tg:
        task = tg.create_task(inner(), name="inner-task")
    return task.result()


graph = asyncio.run(main())
assert "inner-task" in graph
assert "main" in graph
```

- `asyncio.print_call_graph()` prints the formatted graph directly.
- Name tasks with `create_task(coro, name=...)` so names appear in inspection tools and tracebacks.
- List pending tasks with `asyncio.all_tasks()` and inspect suspension points with `task.get_stack()`.
