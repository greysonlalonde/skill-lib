# Data modeling

Model domain data with `NewType`, discriminated unions, `Literal`, `LiteralString`, enums, `TypedDict` options and `Unpack`, sentinels, `Annotated`, and `dataclass_transform`.

Lines annotated with `# ty: ignore[rule]` demonstrate code that `ty` rejects.

## Distinct types with `NewType`

Use `NewType` when values share a base type but must not mix, such as session IDs and tool call IDs as `str`, or token counts and byte counts as `int`:

```python
from typing import NewType

SessionId = NewType("SessionId", str)
ToolCallId = NewType("ToolCallId", str)


def cancel_tool_call(call_id: ToolCallId) -> None: ...


def log(text: str) -> None: ...


call_id = ToolCallId("call_1")
cancel_tool_call(call_id)
log(call_id)
```

- Type checkers reject a plain `str` or `SessionId` where `ToolCallId` is expected, while accepting `ToolCallId` where `str` is expected.
- Calling a `NewType` returns its argument unchanged at runtime.
- Wrap raw values once at ingress boundaries such as parsing, config loading, or network handlers.
- Type aliases such as `type ToolCallId = str` provide no separation because both refer to the same type.

### Gotchas

- Operations return the base type: `TokenCount(1) + TokenCount(2)` has type `int` and must be re-wrapped.
- `isinstance` checks and subclassing raise `TypeError` at runtime. Creating a `NewType` from another `NewType` works.
- Base types must be concrete classes or other `NewType` definitions, including concrete generics such as `list[int]`. `ty` rejects unions, `Any`, `Literal`, `Protocol`, and `TypedDict` bases, whereas the runtime skips that check.

### Validating constructors

`SessionId("anything")` accepts arbitrary strings. Route construction through one validation function at system boundaries:

```python
import re
from typing import NewType

SessionId = NewType("SessionId", str)

_SESSION_ID = re.compile(r"sess_[a-z0-9]{8}")


def parse_session_id(raw: str) -> SessionId:
    """Validate session ID format.

    Args:
        raw: Unvalidated session ID string.

    Returns:
        Validated session ID.

    Raises:
        ValueError: If `raw` does not match `sess_` plus 8 lowercase letters or
            digits.
    """
    if not _SESSION_ID.fullmatch(raw):
        raise ValueError(f"invalid session ID: {raw!r}")
    return SessionId(raw)
```

Type checkers cannot block direct `SessionId(...)` calls elsewhere, so keep constructor calls centralized by convention.

### Arithmetic

```python
from typing import NewType

TokenCount = NewType("TokenCount", int)


def total_tokens(prompt: TokenCount, completion: TokenCount) -> TokenCount:
    return TokenCount(prompt + completion)
```

`prompt + completion` evaluates to `int`; omitting `TokenCount(...)` fails return type checking.

### `NewType` vs frozen dataclass

| Need | Choice |
|---|---|
| Separate look-alike primitives with zero runtime cost | `NewType` |
| Enforce validation on construction | Frozen dataclass with `__post_init__` |
| Attach methods or extra fields | Frozen dataclass |
| Support `isinstance` checks at runtime | Frozen dataclass |

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Temperature:
    """Sampling temperature between 0 and 2."""

    value: float

    def __post_init__(self) -> None:
        """Validate temperature range.

        Raises:
            ValueError: If `value` is outside 0 to 2.
        """
        if not 0 <= self.value <= 2:
            raise ValueError(f"temperature out of range: {self.value}")
```

Dataclass wrappers allocate one object per value and expose the underlying float via `t.value`.

## Dataclass discriminated unions

Model tagged variants such as messages, events, or results as distinct frozen dataclasses and enforce exhaustiveness with `assert_never`:

```python
from dataclasses import dataclass
from typing import assert_never


@dataclass(frozen=True)
class Text:
    content: str


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, object]


type Part = Text | ToolCall


def render(part: Part) -> str:
    match part:
        case Text(content=c):
            return c
        case ToolCall(name=n):
            return f"<call {n}>"
        case _:
            assert_never(part)
```

Adding a third variant to `Part` fails type checking at `match` statements that omit the new case.

## Literal-tagged `TypedDict` unions

Use literal-tagged `TypedDict` unions for JSON-shaped dicts such as LLM messages and tool payloads:

```python
from typing import Literal, TypedDict, assert_never


class UserMessage(TypedDict):
    role: Literal["user"]
    content: str


class ToolMessage(TypedDict):
    role: Literal["tool"]
    tool_call_id: str
    content: str


type Message = UserMessage | ToolMessage


def to_text(m: Message) -> str:
    if m["role"] == "user":
        return m["content"]
    elif m["role"] == "tool":
        return f"[{m['tool_call_id']}] {m['content']}"
    else:
        assert_never(m)
```

`ty` narrows `TypedDict` unions on literal-tag comparisons such as `m["role"] == "user"`. End branches with `else: assert_never(m)` so new members cause static errors. Because `TypedDict` instances are plain dicts at runtime, validate incoming JSON at the boundary.

## `Literal` and `LiteralString`

```python
from typing import Literal, LiteralString, assert_never

type Mode = Literal["r", "w"]


def open_flags(mode: Mode) -> int:
    if mode == "r":
        return 0
    elif mode == "w":
        return 1
    else:
        assert_never(mode)


def run_sql(query: LiteralString) -> None: ...


def find_user(name: str) -> None:
    run_sql("select * from users where name = ?")
    run_sql(f"select * from users where name = '{name}'")  # ty: ignore[invalid-argument-type]


open_flags("r")
open_flags("x")  # ty: ignore[invalid-argument-type]
```

- Use `Literal` for small fixed sets of strings or ints in public signatures so callers pass plain values and checkers reject invalid ones.
- Plain `str` variables do not satisfy `Literal`. Annotate variables with the `Literal` type where values are created.
- Use `LiteralString` for SQL queries, shell commands, and format templates so callers cannot interpolate runtime user input into them.

## Enums

```python
import enum
from typing import assert_never


class Color(enum.Enum):
    RED = "r"
    BLUE = "b"


def paint(color: Color) -> str:
    match color:
        case Color.RED:
            return "red"
        case Color.BLUE:
            return "blue"
        case _:
            assert_never(color)


class Status(enum.StrEnum):
    OK = enum.auto()
    FAIL = enum.auto()


def exit_code(status: Status) -> int:
    if status is Status.OK:
        return 0
    return 1
```

- Type checkers narrow enum members via `is`, `==`, or `match`. End branches with `assert_never` to enforce exhaustiveness.
- Use enums when variants need methods, iteration, or a runtime type. Use `Literal` when callers should pass plain strings.
- `StrEnum` members subclass `str` and pass where `str` is expected.

## Typed `**kwargs` with `TypedDict` and `Unpack`

```python
from typing import NotRequired, TypedDict, Unpack


class GenerateOptions(TypedDict):
    temperature: NotRequired[float]
    max_tokens: NotRequired[int]
    stop: NotRequired[list[str]]


def generate(prompt: str, **opts: Unpack[GenerateOptions]) -> str:
    temperature = opts.get("temperature", 0.7)
    return f"{prompt} (t={temperature})"
```

Callers get autocompletion and static errors on wrongly typed options, and functions can forward `**opts` to other `Unpack[GenerateOptions]` functions. `ty` 1.3.0 does not report misspelled option keys, whereas mypy and pyright do.

## `TypedDict`: `ReadOnly`, `closed`, and `extra_items`

`ReadOnly` is in `typing` on Python 3.13+. `closed` and `extra_items` are in `typing` on Python 3.15+. Below those versions, import `ReadOnly` and `TypedDict` from `typing_extensions`.

```python
from typing_extensions import ReadOnly, TypedDict


class Settings(TypedDict):
    name: ReadOnly[str]
    retries: int


def bump(settings: Settings) -> None:
    settings["retries"] += 1
    settings["name"] = "other"  # ty: ignore[invalid-assignment]


class Point(TypedDict, closed=True):
    x: int
    y: int


class Headers(TypedDict, extra_items=str):
    status: int


origin: Point = {"x": 0, "y": 0}
tagged: Point = {"x": 0, "y": 0, "z": 0}  # ty: ignore[unknown-typed-dict-constructor-key]
response: Headers = {"status": 200, "content-type": "text/plain"}
```

- Plain `TypedDict` types are open and may contain unknown keys, so iterating keys yields `str` rather than a union of declared key literals.
- `closed=True` forbids extra keys so checkers treat keys as the declared names only.
- `extra_items=T` permits extra keys whose values have type `T`.
- `ReadOnly` forbids assignment to a key and makes that key covariant, allowing functions to accept broader `TypedDict` subtypes.

## Sentinels

Use a sentinel when `None` is a valid value and functions must distinguish omitted arguments from `None`. `sentinel` is built in on Python 3.15+; below 3.15, import it from `typing_extensions` 4.16+.

```python
from collections.abc import Mapping

from typing_extensions import sentinel

MISSING = sentinel("MISSING")


def lookup(
    data: Mapping[str, int | None], key: str, default: int | None | MISSING = MISSING
) -> int | None:
    if default is MISSING:
        return data[key]
    return data.get(key, default)
```

- Sentinels act as their own type in annotations, such as `int | MISSING`.
- Narrow sentinels away with `is MISSING`.
- Older `typing_extensions` releases exposed the deprecated name `Sentinel`.

## `Annotated`

```python
from typing import Annotated

type Port = Annotated[int, "1 to 65535"]


def listen(port: Port) -> int:
    return port


listen(8080)
```

- Type checkers treat `Annotated[T, ...]` as `T`; metadata arguments serve runtime libraries that inspect annotations.
- `Annotated` performs no static validation, so `listen(-1)` passes. Use `NewType` or validated dataclasses to prevent invalid values.

## `dataclass_transform`

Apply `dataclass_transform` to custom decorators, base classes, or metaclasses that synthesize dataclass-like constructors so checkers infer `__init__` from field annotations:

```python
from dataclasses import dataclass
from typing import dataclass_transform


@dataclass_transform(kw_only_default=True, frozen_default=True)
def model[T](cls: type[T]) -> type[T]:
    return dataclass(frozen=True, kw_only=True)(cls)


@model
class User:
    name: str
    age: int = 0


User(name="a")
User("a")  # ty: ignore[missing-argument, too-many-positional-arguments]
User(name=1)  # ty: ignore[invalid-argument-type]
```

Use `dataclass_transform` for custom library model decorators; use `@dataclass` directly for plain data containers.
