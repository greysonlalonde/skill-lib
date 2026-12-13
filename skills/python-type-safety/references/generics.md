# Generics

Write generic functions, classes, and type aliases with PEP 695 syntax, manage variance, support Python 3.11, and use `TypeVarTuple`, `type[T]`, and `TypeForm`.

Lines annotated with `# ty: ignore[rule]` demonstrate code that `ty` rejects.

## PEP 695 generics

```python
from collections.abc import Callable, Iterable, Iterator


def first[T](xs: Iterable[T]) -> T | None:
    for x in xs:
        return x
    return None


def chunk[T](xs: Iterable[T], size: int) -> Iterator[list[T]]:
    buf: list[T] = []
    for x in xs:
        buf.append(x)
        if len(buf) == size:
            yield buf
            buf = []
    if buf:
        yield buf


def max_by[T, K: (int, float, str)](xs: Iterable[T], key: Callable[[T], K]) -> T | None:
    best: T | None = None
    best_key: K | None = None
    for x in xs:
        k = key(x)
        if best_key is None or k > best_key:
            best, best_key = x, k
    return best


class Box[T]:
    def __init__(self, value: T) -> None:
        self.value = value

    def map[U](self, fn: Callable[[T], U]) -> "Box[U]":
        return Box(fn(self.value))


type Pair[T] = tuple[T, T]
```

- `[T: Bound]` specifies an upper bound. `[T: (A, B)]` specifies a constraint where `T` must be one of the listed types.
- PEP 695 infers variance automatically. Module-level `TypeVar` definitions require explicit `covariant=True` or `contravariant=True` for generic classes.
- A type parameter appearing once in a signature relates nothing. Replace single-use type parameters with `object`, because `ty` does not flag them.

## Variance

PEP 695 classes infer variance from member usage. Declare variance explicitly on module-level `TypeVar` objects:

| Class uses `T` in | Variance | Module-level `TypeVar` |
|---|---|---|
| Return types and read-only attributes only | Covariant | `TypeVar("T_co", covariant=True)` |
| Parameters only | Contravariant | `TypeVar("T_contra", contravariant=True)` |
| Both positions or mutable attributes | Invariant | `TypeVar("T")` |

```python
from collections.abc import Callable


class Result[T]:
    def __init__(self, value: T) -> None:
        self._value = value

    @property
    def value(self) -> T:
        return self._value


class Animal: ...


class Dog(Animal): ...


def describe(r: Result[Animal]) -> str:
    return type(r.value).__name__


def handle(sink: Callable[[Dog], None]) -> None:
    sink(Dog())


def log_animal(a: Animal) -> None:
    print(a)


dog_result: Result[Dog] = Result(Dog())
describe(dog_result)
handle(log_animal)
```

`Result` returns `T` without accepting `T` after construction, making `T` covariant so `Result[Dog]` satisfies `Result[Animal]`. Type checkers ignore private `_value` attributes during variance inference; exposing a public mutable `value` attribute makes `T` invariant and rejects `describe(dog_result)`. `Callable` parameters are contravariant, so a function accepting `Animal` satisfies `Callable[[Dog], None]`.

**Frozen dataclasses are invariant on Python 3.13+.** Dataclasses generate `__replace__` taking fields as parameters, which makes type checkers infer invariance. `describe(Result(Dog()))` can pass because the checker infers `Result[Animal]` for the literal call, whereas passing a variable typed `Result[Dog]` fails.

## Old-style syntax for Python 3.11

```python
import functools
from collections.abc import Callable, Iterable
from typing import Generic, ParamSpec, TypeAlias, TypeVar

T = TypeVar("T")
K = TypeVar("K", int, float, str)
P = ParamSpec("P")
R = TypeVar("R")

Pair: TypeAlias = "tuple[T, T]"


def first(xs: Iterable[T]) -> T | None:
    for x in xs:
        return x
    return None


def timed(fn: Callable[P, R]) -> Callable[P, R]:
    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)

    return wrapper


class Box(Generic[T]):
    def __init__(self, value: T) -> None:
        self.value = value
```

Module-level `TypeVar` bindings share module scope, so give constrained or bounded variables descriptive names such as `NumT` or `MsgT` instead of reusing `T`.

## Type parameter defaults

Type parameter defaults require Python 3.13+. Below 3.13, use `TypeVar("T", default=...)` from `typing_extensions`.

```python
class Page[T, Cursor = str]:
    def __init__(self, items: list[T], next_cursor: Cursor | None = None) -> None:
        self.items = items
        self.next_cursor = next_cursor


def cursors(a: Page[int], b: Page[int, bytes]) -> tuple[str | None, bytes | None]:
    return a.next_cursor, b.next_cursor
```

- `Page[int]` resolves to `Page[int, str]`.
- Place parameters with defaults after parameters without defaults.
- Add a default when appending a new type parameter to a published class so existing annotations continue working.

## `TypeVarTuple`

```python
def head[T, *Rest](items: tuple[T, *Rest]) -> T:
    return items[0]


def pair_up[*Ts](*args: *Ts) -> tuple[*Ts]:
    return args


first: int = head((1, "a", 2.0))
both: tuple[int, str] = pair_up(1, "a")
```

- `*Ts` represents an arbitrary sequence of types, preserving positional types in tuples and `*args`.
- Use `ParamSpec` rather than `*Ts` to forward callable arguments. `ParamSpec` preserves keyword arguments, and `ty` 1.3.0 does not cross-check `fn: Callable[[*Ts], R]` against `*args: *Ts`.
- Python typing cannot map a type constructor over a `TypeVarTuple`. Expressing a tuple of `Awaitable[T]` values requires fixed-arity overloads.

## `type[T]`

```python
class Plugin:
    def __init__(self) -> None:
        self.started = False


class Cache(Plugin): ...


def create[T: Plugin](cls: type[T]) -> T:
    return cls()


cache: Cache = create(Cache)
```

- `type[T]` accepts a class object and returns an instance of that class.
- The bound class `__init__` defines the checked constructor contract. Subclasses adding required constructor parameters fail at runtime without static errors; prefer `Callable[[], T]` when construction signatures vary.

## `TypeForm`

Use `TypeForm[T]` to annotate parameters accepting type expressions such as `int | None` or `list[str]`, whereas `type[T]` accepts classes only. `TypeForm` is in `typing` from Python 3.15 and in `typing_extensions` below 3.15.

```python
import json
from typing import cast

from typing_extensions import TypeForm


def parse_as[T](form: TypeForm[T], raw: str) -> T:
    return cast("T", json.loads(raw))


count: int | None = parse_as(int | None, "1")
names: list[str] = parse_as(list[str], '["a"]')
```

Validate values at runtime inside the implementation, because `TypeForm` carries type information only for static checking.
