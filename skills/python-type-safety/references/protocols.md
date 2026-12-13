# Protocols

Define structural interfaces with `typing.Protocol` so user objects conform without inheriting from library classes.

## Basic protocols

```python
from collections.abc import Iterable
from typing import Protocol


class ChatModel(Protocol):
    @property
    def name(self) -> str: ...
    async def complete(self, prompt: str, *, max_tokens: int = ...) -> str: ...


async def complete_all(model: ChatModel, prompts: Iterable[str]) -> list[str]:
    return [await model.complete(p) for p in prompts]


class EchoModel:
    name = "echo"

    async def complete(self, prompt: str, *, max_tokens: int = 256) -> str:
        return f"{self.name}: {prompt}"[:max_tokens]
```

`EchoModel` satisfies `ChatModel` without importing or inheriting from `ChatModel`.

## Callback protocols

`Callable[[...], R]` cannot express keyword arguments, defaults, or overloads. Define a `Protocol` with `__call__` for callbacks with richer signatures:

```python
from typing import Protocol


class OnToken(Protocol):
    def __call__(self, token: str, *, index: int, final: bool = False) -> None: ...


def stream(text: str, on_token: OnToken) -> None:
    words = text.split()
    for i, w in enumerate(words):
        on_token(w, index=i, final=i == len(words) - 1)


def printer(token: str, *, index: int, final: bool = False) -> None:
    print(index, token, "(end)" if final else "")


stream("hello typed world", printer)
```

Parameter names in protocols are part of the contract. A callback defined as `(tok, *, index, final)` fails conformance because callers might pass `token=` by keyword. Mark parameters positional-only, such as `token: str, /`, when names should not constrain implementers.

## Design rules

- **Declare read-only members as `@property`.** A plain `name: str` member declares a writable attribute, making the member invariant and rejecting properties or `Final` attributes. A `@property` member accepts class attributes, instance attributes, and properties.
- **Match full method signatures:** parameter kinds, keyword-only markers, defaults, types, and parameter names. `ty` rejects `complete(self, text)` against `complete(self, prompt)`. Mark parameters positional-only with `/` when names should not be part of the API.
- **Keep protocols small.** Require only the one or two methods a function calls rather than a full client interface. Compose protocols by inheriting from them and re-listing `Protocol`, as in `class ReadWrite(Reader, Writer, Protocol): ...`. Omitting `Protocol` creates a regular class instead.
- **Write generic protocols with PEP 695 syntax.** Checkers infer variance from member usage.
- **Return `Self`** from methods such as `clone` or `with_options` so implementations preserve their concrete types.
- **Prefer `Callable[[A], R]`** for plain positional callbacks, and reserve callback protocols for keyword arguments, defaults, or overloads.

## Checking conformance at definition

Structural conformance checks run only where objects are passed as the protocol, allowing broken implementations to pass unnoticed until called. Inherit from the protocol explicitly in internal implementations so signature errors report at class definition and missing members report at instantiation:

```python
from typing import Protocol, override


class Tool(Protocol):
    @property
    def name(self) -> str: ...
    async def run(self, args: dict[str, object], /) -> str: ...


class SearchTool(Tool):
    @property
    @override
    def name(self) -> str:
        return "search"

    @override
    async def run(self, args: dict[str, object], /) -> str:
        return f"results for {args.get('q')}"
```

Mark implemented methods with `@override`, placing `@property` above `@override`. `ty` enforces `@override` via `missing-override-decorator` under `all = "error"`.

## Shallow `runtime_checkable` checks

`isinstance(x, Proto)` checks only that member names exist, ignoring signatures and types, and `issubclass()` fails on protocols with non-method members. Use `@runtime_checkable` only for coarse dispatch, never for validation.

## Protocol vs ABC

Use `Protocol` for external objects users supply without importing or inheriting from library base classes, verified statically. Use `abc.ABC` for library-owned hierarchies needing shared implementation or runtime instantiation checks. Libraries can expose a `Protocol` in public annotations and optionally provide a base class implementing it.

## Standard library protocols

Reuse built-in protocols before defining custom ones:

| Need | Protocol |
|---|---|
| Iteration, length, hashing, awaiting | `collections.abc.Iterable`, `Sized`, `Hashable`, `Awaitable` |
| Sync or async context managers | `contextlib.AbstractContextManager`, `AbstractAsyncContextManager` |
| Numeric conversion or indexing | `typing.SupportsInt`, `SupportsFloat`, `SupportsIndex` |
| Orderable values for `max` or `sorted` keys | Define a small `__lt__` protocol below, or import `_typeshed.SupportsRichComparison` under `if TYPE_CHECKING:` |

## Comparable protocol

A small `__lt__` protocol outperforms a constraint tuple such as `(int, float, str)` by accepting user classes, `datetime`, and `Decimal`.

```python
from collections.abc import Callable, Iterable
from typing import Any, Protocol


class SupportsLessThan(Protocol):
    def __lt__(self, other: Any, /) -> bool: ...  # noqa: ANN401 - mirrors typeshed's SupportsDunderLT[Any]


def max_by[T, K: SupportsLessThan](xs: Iterable[T], key: Callable[[T], K]) -> T | None:
    best: T | None = None
    best_key: K | None = None
    for x in xs:
        k = key(x)
        if best_key is None or best_key < k:
            best, best_key = x, k
    return best


words = ["a", "abc", "ab"]
longest = max_by(words, len)
```

`other: Any` mirrors typeshed. Typing `other` as `Self` is stricter and rejects types whose `__lt__` accepts broader types.

## Generic protocols

```python
from typing import Protocol


class Sink[T](Protocol):
    def send(self, item: T, /) -> None: ...


class Source[T](Protocol):
    def receive(self) -> T: ...


class Event: ...


class Click(Event): ...


class EventLog:
    def __init__(self) -> None:
        self.events: list[Event] = []

    def send(self, item: Event, /) -> None:
        self.events.append(item)


def emit_clicks(sink: Sink[Click]) -> None:
    sink.send(Click())


emit_clicks(EventLog())
```

`Sink` is contravariant because `T` appears only in parameter positions, so a sink accepting `Event` satisfies `Sink[Click]`. `Source` is covariant.

## Class objects and factories

Prefer a factory callable over `type[Proto]` when accepting something that constructs protocol instances. `type[Proto]` accepts classes implementing the protocol without checking constructor parameters against `__init__`. `Callable[[], Store]` enforces the construction signature and accepts plain factory functions.

```python
from collections.abc import Callable
from typing import Protocol


class Store(Protocol):
    def get(self, key: str, /) -> bytes | None: ...
    def put(self, key: str, value: bytes, /) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    def get(self, key: str, /) -> bytes | None:
        return self._data.get(key)

    def put(self, key: str, value: bytes, /) -> None:
        self._data[key] = value


def make_cache(factory: Callable[[], Store]) -> Store:
    store = factory()
    store.put("created", b"1")
    return store


cache = make_cache(MemoryStore)
```

Classes are callables returning instances, so `MemoryStore` satisfies `Callable[[], Store]`.

## Attribute protocol members

```python
from typing import Protocol


class Named(Protocol):
    @property
    def name(self) -> str: ...


class Renamable(Protocol):
    name: str


class Fixed:
    @property
    def name(self) -> str:
        return "fixed"


class Plain:
    def __init__(self) -> None:
        self.name = "plain"


def show(x: Named) -> str:
    return x.name


def rename(x: Renamable, new: str) -> None:
    x.name = new


show(Fixed())
show(Plain())
rename(Plain(), "other")
```

Calling `rename(Fixed(), "x")` fails type checking because a read-only property does not satisfy a mutable `name: str` member. Declare read-only protocol attributes with `@property`.
