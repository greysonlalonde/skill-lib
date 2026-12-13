# Errors, logging, and resources

Handle exceptions without hiding failures, validate inputs at boundaries, log tracebacks safely, and close resources deterministically.

## Swallowed exceptions

```python
import json


def load_config_bad(text: str) -> dict[str, int]:
    try:
        config: dict[str, int] = json.loads(text)
    except Exception:
        return {}
    return config


def load_config(text: str) -> dict[str, int]:
    try:
        config: dict[str, int] = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"config is not valid JSON: {error.msg}") from error
    return config


assert load_config_bad("{broken") == {}

try:
    load_config("{broken")
except ValueError as error:
    assert "not valid JSON" in str(error)
```

- Catching `Exception` with `pass` or a fallback value turns bugs into corrupted state far from the cause.
- Catch specific exception types the code can recover from and let unexpected errors propagate.
- Bare `except:` catches `KeyboardInterrupt`, `SystemExit`, and `asyncio.CancelledError`.
- Suppress one expected error explicitly with `with contextlib.suppress(FileNotFoundError):`.
- Place top-level fallback handlers only at program boundaries such as request handlers, worker loops, or `main`, logging the traceback and reporting failure.

## Lost cause when re-raising

```python
def port_bad(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise RuntimeError("bad port")


def port(text: str) -> int:
    try:
        return int(text)
    except ValueError as error:
        raise RuntimeError(f"bad port: {text!r}") from error


try:
    port("http")
except RuntimeError as error:
    assert isinstance(error.__cause__, ValueError)
```

- Chain exceptions with `raise New(...) from error` so tracebacks record the direct cause instead of reporting a secondary handling failure.
- Use `raise New(...) from None` only when hiding the original error improves clarity.
- Include the invalid value in the exception message.

## `assert` for validation

Running Python with `-O` strips `assert` statements, making them unsafe for runtime validation.

```python
import subprocess
import sys

code = """
def withdraw(balance: int, amount: int) -> int:
    assert amount <= balance, "insufficient funds"
    return balance - amount

print(withdraw(10, 50))
"""

normal = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
optimized = subprocess.run(
    [sys.executable, "-O", "-c", code], capture_output=True, text=True, check=False
)

assert "AssertionError: insufficient funds" in normal.stderr
assert optimized.stdout.strip() == "-40"
```

- Raise `ValueError` or a domain exception for invalid input.
- Reserve `assert` for tests and internal invariants that only a bug can violate.

## Batches stopping at the first failure

```python
from dataclasses import dataclass, field


@dataclass
class BatchResult:
    """Results and failures of one batch, keyed by item index."""

    succeeded: dict[int, int] = field(default_factory=dict)
    failed: dict[int, str] = field(default_factory=dict)


def parse_all_bad(items: list[str]) -> list[int]:
    return [int(item) for item in items]


def parse_all(items: list[str]) -> BatchResult:
    result = BatchResult()
    for index, item in enumerate(items):
        try:
            result.succeeded[index] = int(item)
        except ValueError as error:
            result.failed[index] = str(error)
    return result


try:
    parse_all_bad(["1", "x", "3"])
except ValueError:
    pass

result = parse_all(["1", "x", "3"])
assert result.succeeded == {0: 1, 2: 3}
assert list(result.failed) == [1]
```

- Choose fail-fast or partial-success semantics per batch and encode that choice in the return type.
- Catch the specific item-level exception rather than `Exception`.
- Return failures to callers instead of logging them and returning only successes.

## Boundary validation

```python
from pydantic import BaseModel, EmailStr, Field, ValidationError


class CreateUser(BaseModel):
    """Validated input for user creation."""

    email: EmailStr
    age: int = Field(ge=0, le=150)


def create_user_bad(data: dict[str, object]) -> dict[str, object]:
    return {"id": 1, **data}


def create_user(data: dict[str, object]) -> dict[str, object]:
    user = CreateUser.model_validate(data)
    return {"id": 1, **user.model_dump()}


assert create_user_bad({"email": "not-an-email", "age": -5})["age"] == -5

try:
    create_user({"email": "not-an-email", "age": -5})
except ValidationError as error:
    assert error.error_count() == 2
```

- Validate data once at ingress boundaries such as HTTP handlers, CLIs, queue consumers, and file readers, then pass typed objects internally.
- Avoid re-validating identical values at lower layers.
- `EmailStr` requires `pydantic[email]`.

## `None` as an error signal

```python
def find_port_bad(config: dict[str, str]) -> int | None:
    try:
        return int(config["port"])
    except (KeyError, ValueError):
        return None


def find_port(config: dict[str, str]) -> int | None:
    text = config.get("port")
    if text is None:
        return None
    try:
        return int(text)
    except ValueError as error:
        raise ValueError(f"port must be a number, got {text!r}") from error


assert find_port_bad({}) is None
assert find_port_bad({"port": "http"}) is None

assert find_port({}) is None
try:
    find_port({"port": "http"})
except ValueError as error:
    assert "'http'" in str(error)
```

Return `None` for missing values and raise for malformed values so callers can distinguish absent settings from invalid configuration.

## Logging mistakes

```python
import logging

logger = logging.getLogger("payments")


def charge_bad(user: str, amount: int) -> bool:
    try:
        raise ConnectionError("gateway down")
    except ConnectionError as error:
        logger.error(f"charge failed for {user}: {error}")
        return False


def charge(user: str, amount: int) -> bool:
    try:
        raise ConnectionError("gateway down")
    except ConnectionError:
        logger.exception("charge failed for user=%s amount=%d", user, amount)
        return False


records: list[logging.LogRecord] = []
handler = logging.Handler()
handler.emit = records.append  # ty: ignore[invalid-assignment]
logger.addHandler(handler)

charge_bad("ada", 5)
charge("ada", 5)

assert records[0].exc_info is None
assert records[1].exc_info is not None
assert records[1].args == ("ada", 5)
```

- Use `logger.exception(...)` inside `except` blocks to capture tracebacks; `logger.error(str(e))` drops them.
- Pass log parameters lazily as `%s` arguments rather than f-strings so disabled levels skip formatting and log aggregators group messages cleanly.
- Standard `logging` rejects arbitrary keyword arguments such as `logger.info("x", user=user)` with `TypeError`; pass `extra={"user": user}` for stdlib logging, reserving keyword arguments for `structlog`.
- Never log secrets, tokens, or raw request bodies.
- Either log an error or raise it, never both, to avoid duplicate logs at multiple layers.
- Libraries should fetch loggers with `logging.getLogger(__name__)` without configuring handlers.

## Unclosed resources

```python
import tempfile
from pathlib import Path


def first_line_bad(path: Path) -> str:
    handle = open(path, encoding="utf-8")
    return handle.readline()


def first_line(path: Path) -> str:
    with path.open(encoding="utf-8") as handle:
        return handle.readline()


with tempfile.TemporaryDirectory() as tmpdir:
    path = Path(tmpdir) / "log.txt"
    path.write_text("one\ntwo\n", encoding="utf-8")
    assert first_line(path) == "one\n"
```

- Manage files, sockets, locks, database connections, transactions, HTTP clients, temporary directories, and executor pools with `with` blocks.
- Run tests with `-W error::ResourceWarning` to surface leaked files, sockets, or clients.
- When resource lifetimes span multiple functions, assign ownership to one context manager object.
