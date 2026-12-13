# Language traps

Avoid subtle Python runtime pitfalls involving truthiness, floating-point math, timezones, collection mutation, file encodings, and default evaluation.

## Truthiness check vs `is None`

`0`, `""`, `[]`, and `0.0` evaluate as falsy, so `if not value` conflates valid empty or zero values with `None`.

```python
def discount_bad(price: float, percent: float | None = None) -> float:
    if not percent:  # ty: ignore[truthiness-test-of-none-union]
        percent = 10
    return price * (1 - percent / 100)


def discount(price: float, percent: float | None = None) -> float:
    if percent is None:
        percent = 10
    return price * (1 - percent / 100)


assert discount_bad(100, 0) == 90
assert discount(100, 0) == 100
```

- Test `is None` when `None` represents an omitted value; `value or default` has the same bug.
- Compare against `None` with `is`, because `== None` invokes `__eq__`.
- `ty` flags the bug above as `truthiness-test-of-none-union` when enabled.

## Float equality and money

Binary floats cannot represent most decimal fractions accurately.

```python
import math
from decimal import Decimal

assert 0.1 + 0.2 != 0.3
assert math.isclose(0.1 + 0.2, 0.3)

assert Decimal("0.10") + Decimal("0.20") == Decimal("0.30")
assert Decimal(0.1) != Decimal("0.1")
```

- Compare floats with `math.isclose`.
- Store money as `Decimal` constructed from strings or as integer minor units such as cents. Constructing `Decimal(0.1)` from a float copies the binary rounding error.

## Naive datetimes

Timezone-naive datetimes depend on host configuration and raise `TypeError` when compared against timezone-aware datetimes.

```python
from datetime import UTC, datetime

naive = datetime.now()
aware = datetime.now(UTC)

assert naive.tzinfo is None
assert aware.tzinfo is UTC

try:
    _ = naive < aware  # ty: ignore[unsupported-operator]
except TypeError as error:
    assert "offset-naive and offset-aware" in str(error)
```

- Call `datetime.now(UTC)`. Store and compare timestamps in UTC, converting to local time only for display.
- Avoid `datetime.utcnow()` and `datetime.utcfromtimestamp()`, deprecated since Python 3.12 because they return naive datetimes.
- Parse ISO timestamps with explicit offsets, such as `datetime.fromisoformat("2026-12-09T10:00:00+00:00")`.
- `ty` tracks timezone awareness and reports naive-vs-aware comparisons as `unsupported-operator`.

## Mutating collections while iterating

Removing elements from a list during iteration skips the element following the removed item.

```python
def drop_negatives_bad(numbers: list[int]) -> list[int]:
    for number in numbers:
        if number < 0:
            numbers.remove(number)
    return numbers


def drop_negatives(numbers: list[int]) -> list[int]:
    return [number for number in numbers if number >= 0]


assert drop_negatives_bad([-1, -2, 3]) == [-2, 3]
assert drop_negatives([-1, -2, 3]) == [3]
```

- Build a new list instead of mutating in place.
- Mutating dict keys during iteration raises `RuntimeError`; iterate over `list(d)` instead.

## Text files without UTF-8 encoding

Text-mode `open(path)` defaults to UTF-8 on Python 3.15+, whereas earlier versions default to the platform locale encoding.

```python
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmpdir:
    path = Path(tmpdir) / "note.txt"
    path.write_text("café", encoding="utf-8")
    assert path.read_text(encoding="utf-8") == "café"
    assert path.read_bytes() == b"caf\xc3\xa9"
```

- Pass `encoding="utf-8"` explicitly whenever supporting Python below 3.15.

## Other common traps

| Trap | Fix |
|---|---|
| Mutable default argument such as `items=[]` or `datetime.now()` | Default to `None` and instantiate inside the function |
| Mutable class attribute such as `items: list[str] = []` | Use `field(default_factory=list)` in a dataclass |
| Closure capturing a loop variable | Bind via default argument `lambda x, n=n: ...` or `functools.partial` |
| `is` with strings or ints such as `role is "admin"` | Use `==`; reserve `is` for `None`, booleans, sentinels, and enums |
| Shadowing builtins such as `list`, `id`, `type`, `input`, or `filter` | Use descriptive names such as `items`, `user_id`, or `kind` |
| Wildcard import `from module import *` | Import explicit names or the module |
| `raise NotImplemented` | Raise `NotImplementedError` |

## Naming anti-patterns

| Anti-pattern | Fix |
|---|---|
| Cryptic abbreviations such as `usr_repo` | Write full words such as `user_repository` |
| Type suffixes such as `name_list` | Use plain plural or domain names such as `names` |
| Dashes in module or package filenames | Use underscores so modules remain importable |
| Double-underscore attribute mangling `__x` | Use a single leading underscore `_x` for internal attributes |
| Broad single-letter variables | Restrict single-letter names to short-block loop counters, exceptions `e`, and files `f` |
| Exceptions missing the `Error` suffix or lowercased acronyms in class names | End exceptions in `Error` and keep acronyms uppercase such as `HTTPClientFactory` |
