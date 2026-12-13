# Mocking

Replace external boundaries that tests cannot own—network, clock, randomness, and external services—while keeping real objects for project code.

## Choosing a test double

| Need | Use |
|---|---|
| Working stand-in with simple behavior | Fake class |
| Verify how a dependency was called | `create_autospec` |
| Swap a value or environment variable | `monkeypatch` |
| Replace a module-level name that cannot be injected | `patch` with `autospec=True` |
| Fixed HTTP responses | `respx` or `pytest-httpx` |
| Controlled clock | `time-machine` |

Inject dependencies as parameters wherever possible so tests pass doubles directly without patching.

## Fakes

Prefer small fake classes over mocks so type checkers fail immediately when interfaces change.

```python
from typing import Protocol


class Mailer(Protocol):
    """Email sender interface."""

    def send(self, to: str, subject: str) -> None:
        """Send one message."""
        ...


class FakeMailer:
    """In-memory mailer recording sent messages."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, subject: str) -> None:
        """Record one message."""
        self.sent.append((to, subject))


def welcome(mailer: Mailer, email: str) -> None:
    """Send a welcome message."""
    mailer.send(email, "Welcome")


def test_welcome_sends_one_message() -> None:
    mailer = FakeMailer()

    welcome(mailer, "ada@example.test")

    assert mailer.sent == [("ada@example.test", "Welcome")]
```

## Autospecced mocks

Avoid bare `Mock()`, which accepts arbitrary attributes and arguments. Use `create_autospec` so mocks enforce real signatures and reject nonexistent methods or invalid argument counts.

```python
from unittest.mock import create_autospec

import pytest


class Gateway:
    """Payment gateway client."""

    def charge(self, account: str, cents: int) -> str:
        """Charge an account and return a receipt ID."""
        raise NotImplementedError


def checkout(gateway: Gateway, account: str, cents: int) -> str:
    """Charge an account for an order."""
    return gateway.charge(account, cents)


def test_checkout_charges_account() -> None:
    gateway = create_autospec(Gateway, instance=True)
    gateway.charge.return_value = "r-1"

    receipt = checkout(gateway, "acct-9", 500)

    assert receipt == "r-1"
    gateway.charge.assert_called_once_with("acct-9", 500)


def test_autospec_rejects_wrong_arguments() -> None:
    gateway = create_autospec(Gateway, instance=True)

    with pytest.raises(TypeError, match="too many positional arguments"):
        gateway.charge("acct-9", 500, "extra")


def test_autospec_rejects_unknown_method() -> None:
    gateway = create_autospec(Gateway, instance=True)

    with pytest.raises(AttributeError, match="refund"):
        gateway.refund("r-1")
```

## Return values and side effects

Use `return_value` for static results and `side_effect` for raised exceptions, ordered result sequences, or custom callables.

```python
from unittest.mock import Mock, call

import pytest


def fetch_with_retry(fetch: Mock, attempts: int) -> str:
    """Call `fetch` until it succeeds or exhausts attempts."""
    for attempt in range(attempts):
        try:
            result: str = fetch()
        except ConnectionError:
            if attempt == attempts - 1:
                raise
        else:
            return result
    raise ValueError("attempts must be positive")


def test_retries_then_succeeds() -> None:
    fetch = Mock(side_effect=[ConnectionError("down"), ConnectionError("down"), "ok"])

    assert fetch_with_retry(fetch, attempts=3) == "ok"
    assert fetch.call_count == 3


def test_gives_up_after_last_attempt() -> None:
    fetch = Mock(side_effect=ConnectionError("down"))

    with pytest.raises(ConnectionError, match="down"):
        fetch_with_retry(fetch, attempts=2)

    assert fetch.call_args_list == [call(), call()]
```

## Checking calls

| Assertion | Passes when |
|---|---|
| `m.assert_called_once_with(1, key="a")` | Called once with exact arguments |
| `m.assert_called_with(1)` | Last call matched arguments |
| `m.assert_any_call(1)` | Any call matched arguments |
| `m.assert_not_called()` | Never called |
| `m.assert_has_calls([call(1), call(2)])` | Calls occurred in order |
| `m.call_args.kwargs["key"]` | Reads one keyword argument from the last call |

Assert return values and state changes first, and call expectations second, to avoid coupling tests to internal call structure. Use `unittest.mock.ANY` for ignored arguments.

## Patch where names are looked up

Patch names in the module that imports and calls them, not the module where they are defined—for `from myapp.clock import now` inside `myapp/orders.py`, patch `"myapp.orders.now"`.

```python
from os import getcwd
from unittest.mock import patch


def describe_directory() -> str:
    """Return a label for the current working directory."""
    return f"in {getcwd()}"


def test_describe_directory() -> None:
    target = f"{__name__}.getcwd"

    with patch(target, autospec=True, return_value="/srv/app") as fake:
        assert describe_directory() == "in /srv/app"

    fake.assert_called_once_with()
```

- Always pass `autospec=True` to preserve real signatures.
- Prefer `with patch(...)` or `monkeypatch.setattr` over stacked `@patch` decorators, which inject arguments in reverse order.
- Use `patch.object(obj, "name")` for object attributes and `patch.dict(os.environ, {"KEY": "v"})` for scoped dict mutations.

## Async mocks

`create_autospec` and `patch` automatically return `AsyncMock` for `async def` functions.

```python
import asyncio
from unittest.mock import AsyncMock, create_autospec


class Client:
    """Async API client."""

    async def get(self, path: str) -> dict[str, str]:
        """Fetch one resource."""
        raise NotImplementedError


async def user_name(client: Client, user_id: int) -> str:
    """Return user name for `user_id`."""
    body = await client.get(f"/users/{user_id}")
    return body["name"]


def test_user_name_reads_body() -> None:
    client = create_autospec(Client, instance=True)
    client.get.return_value = {"name": "Ada"}

    assert asyncio.run(user_name(client, 7)) == "Ada"
    assert isinstance(client.get, AsyncMock)
    client.get.assert_awaited_once_with("/users/7")
```

In async test suites, decorate tests with `@pytest.mark.asyncio` and await directly.

## Time

Control `datetime`, `time.time`, and `time.monotonic` with `time-machine`, or accept current timestamps as parameters so no clock library is needed.

```python
from datetime import UTC, datetime, timedelta

import time_machine


def is_expired(expires_at: datetime) -> bool:
    """Return True when `expires_at` has passed."""
    return datetime.now(UTC) >= expires_at


@time_machine.travel(datetime(2026, 1, 15, 10, 0, tzinfo=UTC), tick=False)
def test_not_expired_before_deadline() -> None:
    assert not is_expired(datetime(2026, 1, 15, 11, 0, tzinfo=UTC))


def test_expires_after_an_hour(time_machine: time_machine.TimeMachineFixture) -> None:
    time_machine.move_to(datetime(2026, 1, 15, 10, 0, tzinfo=UTC), tick=False)
    deadline = datetime.now(UTC) + timedelta(hours=1)

    time_machine.shift(timedelta(minutes=59))
    assert not is_expired(deadline)

    time_machine.shift(timedelta(minutes=1))
    assert is_expired(deadline)
```

- Pass `tick=False` to freeze the clock instead of advancing from the target time.
- Always pass timezone-aware datetimes.
- Prefer `time-machine` over `freezegun`, which scans loaded modules for `datetime` imports and runs slower.

## HTTP mocking

Intercept `httpx` requests without opening sockets using `respx` or `pytest-httpx`. Unmatched routes fail tests immediately; test error statuses and timeouts alongside success paths.

```python
import httpx
import pytest
import respx


def fetch_user(client: httpx.Client, user_id: int) -> str:
    """Return user name from the API."""
    response = client.get(f"https://api.example.test/users/{user_id}")
    response.raise_for_status()
    name: str = response.json()["name"]
    return name


def test_fetch_user(respx_mock: respx.MockRouter) -> None:
    route = respx_mock.get("https://api.example.test/users/7").respond(
        json={"name": "Ada"}
    )

    with httpx.Client() as client:
        assert fetch_user(client, 7) == "Ada"

    assert route.call_count == 1


def test_fetch_user_raises_on_404(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("https://api.example.test/users/8").respond(status_code=404)

    with httpx.Client() as client, pytest.raises(httpx.HTTPStatusError, match="404"):
        fetch_user(client, 8)


def test_fetch_user_raises_on_timeout(respx_mock: respx.MockRouter) -> None:
    respx_mock.get("https://api.example.test/users/9").mock(
        side_effect=httpx.ConnectTimeout
    )

    with httpx.Client() as client, pytest.raises(httpx.ConnectTimeout):
        fetch_user(client, 9)
```

With `pytest-httpx`, unused registered responses also fail the test:

```python
import httpx
from pytest_httpx import HTTPXMock


def test_health(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url="https://api.example.test/health", json={"ok": True})

    with httpx.Client() as client:
        assert client.get("https://api.example.test/health").json() == {"ok": True}
```

Use `responses` for `requests` and `aioresponses` for `aiohttp`.

## Recorded HTTP responses

Use `pytest-recording` with `@pytest.mark.vcr` to record real responses once and replay cassettes under `--block-network`:

```bash
uv run pytest --record-mode=once tests/test_api.py
```

- Recording writes `cassettes/<test file>/<test name>.yaml`; subsequent runs replay cassettes and fail on unrecorded requests.
- Scrub secrets before committing cassettes by defining a `vcr_config` fixture returning `{"filter_headers": ["authorization"]}`.
- Re-record cassettes periodically when upstream services change.

## Randomness

Inject a seeded `random.Random` instance instead of patching the `random` module.

```python
import random


def pick_winner(names: list[str], rng: random.Random) -> str:
    """Return one name selected by `rng`."""
    return rng.choice(names)


def test_pick_winner_is_repeatable() -> None:
    names = ["ada", "bob", "cy"]

    first = pick_winner(names, random.Random(7))  # noqa: S311
    second = pick_winner(names, random.Random(7))  # noqa: S311

    assert first == second
```
