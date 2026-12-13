# Fixtures

Write setup and teardown with `yield`, choose fixture scopes, share via `conftest.py`, and use pytest's built-in fixtures.

## Teardown with yield

Place setup before `yield` and teardown after it. Teardown runs whether tests pass, fail, or raise, except when setup itself raises.

```python
from collections.abc import Iterator

import pytest


EVENTS: list[str] = []


@pytest.fixture
def resource() -> Iterator[str]:
    """Record setup and teardown around a test."""
    EVENTS.append("setup")
    yield "resource"
    EVENTS.append("teardown")


def test_uses_resource(resource: str) -> None:
    assert resource == "resource"
    assert EVENTS[-1] == "setup"
```

Annotate yield fixtures as `Iterator[T]` and corresponding test parameters as `T`.

## Scopes

| Scope | Lifetime |
|---|---|
| `function` | One value per test, default |
| `class` | One value per test class |
| `module` | One value per test file |
| `package` | One value per test directory |
| `session` | One value per worker process |

```python
from collections.abc import Iterator

import pytest


STARTS: list[str] = []


@pytest.fixture(scope="module")
def server() -> Iterator[dict[str, bool]]:
    """Start one fake server for this file."""
    STARTS.append("start")
    state = {"running": True}
    yield state
    state["running"] = False


def test_server_runs(server: dict[str, bool]) -> None:
    assert server["running"]


def test_server_started_once(server: dict[str, bool]) -> None:
    assert server["running"]
    assert STARTS == ["start"]
```

- Default to `function` scope unless setup is expensive, because wider scopes share state across tests.
- Never request a narrower fixture from a wider one; requesting `tmp_path` from a `session` fixture raises `ScopeMismatch`—use `tmp_path_factory` instead.
- Under `pytest-xdist`, `session` fixtures run once per worker process rather than once per suite.
- Never mutate values returned by wide-scoped fixtures inside tests.

## Factory fixtures

Return a builder function when tests require multiple objects or varied arguments so tests specify only the fields under test.

```python
from collections.abc import Callable
from dataclasses import dataclass

import pytest


@dataclass(frozen=True, slots=True)
class User:
    """User record."""

    name: str
    admin: bool


@pytest.fixture
def make_user() -> Callable[..., User]:
    """Return a factory building users with default fields."""

    def build(name: str = "ada", *, admin: bool = False) -> User:
        return User(name=name, admin=admin)

    return build


def test_admin_flag(make_user: Callable[..., User]) -> None:
    assert make_user(admin=True).admin
    assert not make_user("bob").admin
```

## Composing fixtures

Request dependent fixtures by parameter name; pytest sets them up in dependency order and tears them down in reverse order.

```python
import pytest


@pytest.fixture
def settings() -> dict[str, str]:
    """Return test settings."""
    return {"region": "eu"}


@pytest.fixture
def client(settings: dict[str, str]) -> dict[str, str]:
    """Return a client configured from test settings."""
    return {"endpoint": f"https://{settings['region']}.example.test"}


def test_client_uses_region(client: dict[str, str]) -> None:
    assert client["endpoint"] == "https://eu.example.test"
```

## Autouse fixtures

Apply `autouse=True` sparingly for invisible isolation such as resetting global caches across a file or directory.

```python
from collections.abc import Iterator

import pytest


CACHE: dict[str, int] = {}


@pytest.fixture(autouse=True)
def clean_cache() -> Iterator[None]:
    """Clear the cache after a test completes."""
    yield
    CACHE.clear()


def test_first_write() -> None:
    CACHE["a"] = 1
    assert CACHE == {"a": 1}


def test_cache_is_empty_again() -> None:
    assert CACHE == {}
```

## Parametrized fixtures

Use `params` to run dependent tests once per value, assigning `request.param` to an annotated local because its type is `Any`.

```python
import pytest


@pytest.fixture(params=["json", "msgpack"])
def codec(request: pytest.FixtureRequest) -> str:
    """Return one codec name per parametrized run."""
    name: str = request.param
    return name


def test_codec_is_known(codec: str) -> None:
    assert codec in {"json", "msgpack"}
```

## `conftest.py` and overriding

Never import from `conftest.py`; pytest discovers and loads `conftest.py` files automatically.

```text
tests/
  conftest.py              # Fixtures shared across tests
  unit/
    test_orders.py
  integration/
    conftest.py            # Fixtures for integration tests only
    test_orders_api.py
```

- Fixtures defined closer to a test override same-named fixtures higher up: test-file fixtures override subdirectory `conftest.py`, which overrides root `conftest.py`.
- Keep `conftest.py` limited to fixtures and pytest hooks; place direct helper functions in the package or return them from factory fixtures.

## `tmp_path`

Use `tmp_path` for an isolated temporary `pathlib.Path` directory per test, and `tmp_path_factory` for session-scoped directories.

```python
from pathlib import Path

import pytest


def write_report(directory: Path, lines: list[str]) -> Path:
    """Write lines to `report.txt` and return its path."""
    path = directory / "report.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_report_holds_lines(tmp_path: Path) -> None:
    path = write_report(tmp_path, ["a", "b"])

    assert path.read_text(encoding="utf-8") == "a\nb"


@pytest.fixture(scope="session")
def shared_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return one temporary directory for the session."""
    return tmp_path_factory.mktemp("shared")


def test_shared_dir_exists(shared_dir: Path) -> None:
    assert shared_dir.is_dir()
```

## `monkeypatch`

Use `monkeypatch` to override environment variables, attributes, or working directories for one test with automatic restoration.

```python
import os
from pathlib import Path

import pytest


def database_url() -> str:
    """Return database URL from the environment."""
    return os.environ.get("DATABASE_URL", "sqlite://")


class Limits:
    """Request limits."""

    max_items = 100


def test_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://db.test/app")

    assert database_url() == "postgresql://db.test/app"


def test_url_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert database_url() == "sqlite://"


def test_lower_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Limits, "max_items", 2)

    assert Limits.max_items == 2


def test_runs_in_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)

    assert Path.cwd() == tmp_path.resolve()
```

- Explicitly set or delete environment variables read by tests so host shell values cannot leak in.
- Rely on `setattr` raising on missing attribute names to catch renames.
- Use `monkeypatch` for values and simple swaps; use `unittest.mock` when asserting call arguments.

## `capsys` and `caplog`

```python
import logging
import sys

import pytest


logger = logging.getLogger("orders")


def announce(name: str) -> None:
    """Write a greeting to stdout and log a warning."""
    sys.stdout.write(f"hello {name}\n")
    logger.warning("greeted %s", name)


def test_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    announce("ada")

    assert capsys.readouterr().out == "hello ada\n"


def test_logs_greeting(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="orders"):
        announce("ada")

    assert caplog.record_tuples == [("orders", logging.WARNING, "greeted ada")]
```

Note that `caplog` captures only records propagating to the root logger; loggers with `propagate = False` hide records from it.

## Fixtures in test classes

Group related tests in classes without `__init__` to scope fixtures to that class. pytest creates a fresh instance per test, so attributes set on `self` do not persist across methods. Decorate class-scoped or wider fixtures inside classes with `@classmethod` to avoid pytest 9.2 warnings.

```python
import pytest


class TestCart:
    """Cart behavior tests."""

    @pytest.fixture
    def cart(self) -> list[int]:
        """Return a cart with two item prices."""
        return [100, 250]

    def test_total(self, cart: list[int]) -> None:
        assert sum(cart) == 350

    def test_count(self, cart: list[int]) -> None:
        assert len(cart) == 2
```
