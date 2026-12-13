# Overloads, narrowing, and class signatures

Express argument-dependent return types with `@overload`, narrow types across branches with `TypeIs` and `TypeGuard`, and preserve subclass types with `Self` and `@override`.

## Overloads

Use `@overload` when argument types or literal values determine the return type:

```python
from collections.abc import Callable, Iterable, Mapping
from typing import Literal, overload


@overload
def get[V](d: Mapping[str, V], key: str) -> V | None: ...
@overload
def get[V, D](d: Mapping[str, V], key: str, default: D) -> V | D: ...
def get(d: Mapping[str, object], key: str, default: object = None) -> object:
    return d.get(key, default)


@overload
def find[T](xs: Iterable[T], pred: Callable[[T], bool], *, required: Literal[True]) -> T: ...
@overload
def find[T](
    xs: Iterable[T], pred: Callable[[T], bool], *, required: Literal[False] = ...
) -> T | None: ...
def find[T](xs: Iterable[T], pred: Callable[[T], bool], *, required: bool = False) -> T | None:
    for x in xs:
        if pred(x):
            return x
    if required:
        raise LookupError("no matching element")
    return None
```

- Callers see only the overloaded signatures, not the implementation signature. Type the implementation so it accepts arguments from the overloads and covers their return types.
- Order overloads from most specific to least specific. Overload resolution filters candidates by arity and argument types with special rules for unions and `Any`, then picks the first remaining candidate.
- For a single `bool` flag, prefer two functions such as `find` and `find_required` over overloads.

## Narrowing with `TypeIs` and `TypeGuard`

```python
from typing import TypeGuard, TypeIs  # TypeIs is in typing on 3.13+, else typing_extensions


def is_str(x: object) -> TypeIs[str]:
    return isinstance(x, str)


def is_str_list(xs: list[object]) -> TypeGuard[list[str]]:
    return all(isinstance(x, str) for x in xs)
```

- **Prefer `TypeIs`:** narrows both branches by excluding the target type in the `else` branch. The narrowed type must be consistent with the input type.
- **Use `TypeGuard` when invariance blocks `TypeIs`:** narrows only the `if` branch and permits narrowing to a type that is not a subtype of the input, such as `list[object]` to `list[str]`.

## `Self` and `@override`

```python
from typing import Final, Self, override

DEFAULT_TIMEOUT: Final = 30.0


class Request:
    def __init__(self) -> None:
        self.headers: dict[str, str] = {}

    def header(self, key: str, value: str) -> Self:
        self.headers[key] = value
        return self


class AuthedRequest(Request):
    @override
    def header(self, key: str, value: str) -> Self:
        return super().header(key.lower(), value)
```

- Return `Self` from fluent methods and constructors so subclasses retain their concrete types through method chains.
- Decorate overriding methods with `@override` so renaming or removing a base method becomes a static error.
