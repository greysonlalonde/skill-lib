# Strictness, qualifiers, and type testing

Choose between `object` and `Any`, constrain `cast` and `TYPE_CHECKING` imports, annotate unreachable paths and immutability qualifiers, and verify inferred types with `assert_type`.

Lines annotated with `# ty: ignore[rule]` demonstrate code that `ty` rejects.

## `object` and `Any`

```python
from typing import Any


def loose(x: Any) -> None:  # noqa: ANN401
    x.anything()


def strict(x: object) -> int:
    x.anything()  # ty: ignore[missing-attribute]
    if isinstance(x, str):
        return len(x)
    return 0
```

- `object` accepts arbitrary values and blocks operations until narrowed. `Any` accepts arbitrary values and disables checking on operations.
- Use `object` for functions accepting arbitrary values without returning their input type; use a type parameter when the type flows to the return value.
- `Any` propagates: values read from `Any` become `Any`, disabling static checks for downstream callers.
- Under Python's numeric tower exception, `int` satisfies `float`.

## `cast` and `TYPE_CHECKING`

```python
from __future__ import annotations

import json
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Sequence


def load_names(raw: str) -> list[str]:
    return cast("list[str]", json.loads(raw))


def total(values: Sequence[int]) -> int:
    return sum(values)
```

- `cast` performs no runtime check. Use it only after prior validation or where the type system cannot express a sound invariant, and document why in a comment.
- Type checkers report casting a value to its existing type as a redundant cast.
- Imports inside `if TYPE_CHECKING:` run only during static analysis to break import cycles or avoid costly runtime imports. Because those names do not exist at runtime, reference them only in annotations.
- On Python 3.14+, annotations evaluate lazily without quotes. Below 3.14, add `from __future__ import annotations` or quote forward and `TYPE_CHECKING` annotations.

## `Never`

```python
from typing import Never


def fail(message: str) -> Never:
    raise RuntimeError(message)


def require(value: int | None) -> int:
    if value is None:
        fail("value is required")
    return value
```

Returning `Never` declares that a function never returns normally. Type checkers treat code after the call as unreachable, narrowing `value` to `int` on the return line.

## `Final`, `ClassVar`, and `@final`

```python
from typing import ClassVar, Final, final


class Limits:
    MAX_RETRIES: ClassVar[int] = 3
    floor: Final = 1


limits = Limits()
limits.floor = 2  # ty: ignore[invalid-assignment]
limits.MAX_RETRIES = 4  # ty: ignore[invalid-attribute-access]


@final
class Token:
    def __init__(self, value: str) -> None:
        self.value = value
```

- `Final` prevents reassignment and prevents subclasses from overriding the attribute.
- `ClassVar` marks class-level attributes; assigning through an instance fails type checking.
- `@final` forbids subclassing a class or overriding a method.
- Apply `@final` to classes involved in `isinstance` narrowing so checkers can rule out the class completely in negative branches.

## Testing types

Place `assert_type` assertions in the test suite and run the type checker over tests in CI:

```python
from collections.abc import Iterable
from typing import assert_type


def first[T](xs: Iterable[T]) -> T | None:
    return next(iter(xs), None)


def test_first_preserves_type() -> None:
    assert_type(first([1, 2, 3]), int | None)
    assert_type(first(["a"]), str | None)
```

- `assert_type` is a runtime no-op that fails static checking when the inferred type differs from the expected type.
- To verify that invalid calls remain rejected, place a rule-specific checker ignore comment on the bad call so removing the error triggers an unused-ignore failure.
