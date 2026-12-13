# Assertions, exceptions, and warnings

Structure unit tests clearly and assert values, exceptions, exception groups, and warnings with pytest 9.

## Test structure

Arrange inputs, act once, and assert one behavior so failures point to a single cause. Name tests for behavior—such as `test_total_adds_tax`, not `test_total_2`.

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Line:
    """Single order line."""

    price_cents: int
    quantity: int


def total_cents(lines: list[Line], tax_rate: float) -> int:
    """Return order total with tax in cents."""
    subtotal = sum(line.price_cents * line.quantity for line in lines)
    return round(subtotal * (1 + tax_rate))


def test_total_adds_tax() -> None:
    lines = [Line(price_cents=1000, quantity=2)]

    result = total_cents(lines, tax_rate=0.1)

    assert result == 2200


def test_total_of_no_lines_is_zero() -> None:
    assert total_cents([], tax_rate=0.1) == 0
```

## Assertions

Use plain `assert` so pytest's assertion rewriting prints detailed diffs on failure. Compare whole objects such as `assert user == User(id=1, name="Ada")` rather than stacking separate field assertions that stop at the first mismatch.

```python
import pytest


def test_assertions() -> None:
    assert 0.1 + 0.2 == pytest.approx(0.3)
    assert [0.1 + 0.2, 1.0] == pytest.approx([0.3, 1.0])
    assert {"a": 1, "b": 2} == {"b": 2, "a": 1}
    assert "tax" in "total with tax"
```

## Exceptions and warnings

```python
import warnings

import pytest


def parse_port(text: str) -> int:
    """Parse a TCP port number."""
    port = int(text)
    if not 0 < port < 65536:
        raise ValueError(f"port out of range: {port}")
    return port


def old_api() -> int:
    """Return 1 and emit a deprecation warning."""
    warnings.warn("old_api is deprecated", DeprecationWarning, stacklevel=2)
    return 1


def test_parse_port_rejects_zero() -> None:
    with pytest.raises(ValueError, match="out of range") as exc_info:
        parse_port("0")

    assert "0" in str(exc_info.value)


def test_old_api_warns() -> None:
    with pytest.warns(DeprecationWarning, match="deprecated"):
        assert old_api() == 1


def test_group_holds_value_error() -> None:
    with pytest.RaisesGroup(pytest.RaisesExc(ValueError, match="bad")):
        raise ExceptionGroup("failed", [ValueError("bad input")])
```

- Always pass `match` to `pytest.raises` and `pytest.warns` so unrelated errors of the same type do not pass silently.
- Escape literal `.`, `(`, or `[` characters in `match` patterns with `re.escape`, because `match` runs a regex search.
- Place only the single raising call inside `with pytest.raises(...)`; subsequent lines inside the block never execute.
- Use `pytest.RaisesGroup` to match `ExceptionGroup` instances, such as those raised by `asyncio.TaskGroup`.
