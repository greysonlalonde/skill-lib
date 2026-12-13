# Deprecation

Mark retiring functions, methods, classes, overloads, and parameters with PEP 702 `@deprecated`, emit matching runtime warnings, and verify warnings in tests.

## Basics and checker behavior

`@deprecated` lives in `warnings` on Python 3.13+ and in `typing_extensions` below 3.13. Type checkers flag calls and imports, and runtime calls emit `DeprecationWarning` except on `@overload` stubs.

- State the replacement and removal version in the message.
- Configure runtime behavior with `category=` and `stacklevel=`. `category` defaults to `DeprecationWarning`; `category=None` disables runtime warnings without changing static checking.
- Python hides `DeprecationWarning` by default outside `__main__`, whereas test runners such as pytest display it. Use `category=FutureWarning` when application end users must see runtime warnings.
- `ty` reports deprecated imports such as `from lib import old_fn` and deprecated calls as `deprecated` warnings, and `ty check` exits non-zero on warnings.
- Add `# ty: ignore[deprecated]` on tests that intentionally call deprecated APIs.

## Deprecating one overload

Deprecate a single overload to retire one calling convention while keeping the function. Place `@deprecated` below `@overload`. Because overloads vanish at runtime, emit `warnings.warn(..., DeprecationWarning, stacklevel=2)` inside the implementation:

```python
import warnings
from typing import overload

from typing_extensions import deprecated


@overload
def chunk(xs: list[int], size: int) -> list[list[int]]: ...
@overload
@deprecated("Passing size as a str is deprecated; pass an int")
def chunk(xs: list[int], size: str) -> list[list[int]]: ...
def chunk(xs: list[int], size: int | str) -> list[list[int]]:
    if isinstance(size, str):
        warnings.warn(
            "Passing size as a str is deprecated; pass an int", DeprecationWarning, stacklevel=2
        )
    n = int(size)
    return [xs[i : i + n] for i in range(0, len(xs), n)]
```

## Renaming a parameter

`@deprecated` cannot annotate a single parameter directly. Keep the old keyword in a deprecated overload so legacy calls work, type-check, and trigger warnings:

```python
import warnings
from typing import overload

from typing_extensions import deprecated


@overload
def complete(prompt: str, *, max_tokens: int = 256) -> str: ...
@overload
@deprecated("`limit` is deprecated; use `max_tokens`")
def complete(prompt: str, *, limit: int) -> str: ...
def complete(prompt: str, *, max_tokens: int = 256, limit: int | None = None) -> str:
    if limit is not None:
        warnings.warn("`limit` is deprecated; use `max_tokens`", DeprecationWarning, stacklevel=2)
        max_tokens = limit
    return prompt[:max_tokens]


complete("hello", max_tokens=3)
```

The implementation accepts both keywords, checkers flag only calls passing `limit`, and `warnings.warn` emits the runtime warning.

## Classes and methods

```python
from typing_extensions import deprecated


class Client:
    name = "client"

    def send(self, text: str) -> None:
        print(f"{self.name}: {text}")

    @deprecated("Use send()")
    def post(self, text: str) -> None:
        self.send(text)


@deprecated("Use Client")
class LegacyClient(Client): ...
```

Deprecated classes warn and fail static checks on both instantiation and subclassing, including `class Mine(LegacyClient)`. Deprecated methods behave like deprecated functions.

## Keeping an old name importable

Rebinding `old_name = new_name` attaches no deprecation metadata. Define a deprecated wrapper instead:

```python
from typing_extensions import deprecated


def fetch_json(url: str) -> dict[str, object]:
    return {"url": url}


@deprecated("Use fetch_json() instead; get_json() will be removed in 2.0")
def get_json(url: str) -> dict[str, object]:
    return fetch_json(url)
```

## Testing runtime warnings

```python
import pytest
from typing_extensions import deprecated


@deprecated("Use new()")
def old() -> int:
    return 1


def test_old_warns() -> None:
    with pytest.warns(DeprecationWarning, match="Use new"):
        assert old() == 1  # ty: ignore[deprecated]
```

Adding `# ty: ignore[deprecated]` suppresses the expected checker warning; removing `@deprecated` later makes `ty` flag the unused ignore comment.

Turn deprecation warnings into errors across the test suite with `filterwarnings = ["error::DeprecationWarning"]` under `[tool.pytest]` so internal code cannot accidentally call deprecated APIs. Tests wrapped in `pytest.warns` catch expected warnings cleanly.
