# Property-based tests

Generate wide input spaces with Hypothesis and verify invariants that hold across inputs, shrinking failures to minimal counterexamples.

## When to use Hypothesis

Target code with clear universal invariants while keeping example tests for business-specific cases:

- Parsers and serializers: `decode(encode(x)) == x`.
- Sorting, merging, and deduplication: output preserves order, uniqueness, or length.
- Optimizations with a simple reference implementation to compare against.
- Validators: arbitrary input never triggers unexpected exceptions.

```bash
uv add --dev hypothesis
```

## First property

```python
from itertools import pairwise

from hypothesis import given, strategies as st


def run_length_encode(text: str) -> list[tuple[str, int]]:
    """Return runs of equal characters with their lengths."""
    runs: list[tuple[str, int]] = []
    for char in text:
        if runs and runs[-1][0] == char:
            runs[-1] = (char, runs[-1][1] + 1)
        else:
            runs.append((char, 1))
    return runs


def run_length_decode(runs: list[tuple[str, int]]) -> str:
    """Rebuild text from run-length pairs."""
    return "".join(char * count for char, count in runs)


@given(st.text())
def test_decode_reverses_encode(text: str) -> None:
    assert run_length_decode(run_length_encode(text)) == text


@given(st.text(min_size=1))
def test_neighbor_runs_differ(text: str) -> None:
    runs = run_length_encode(text)

    assert all(a[0] != b[0] for a, b in pairwise(runs))
```

By default, Hypothesis runs 100 generated examples including empty strings and edge-case Unicode.

## Property kinds

| Property | Check |
|---|---|
| Round trip | `decode(encode(x)) == x` |
| Idempotence | `f(f(x)) == f(x)` |
| Invariant | Output length, order, or sum satisfies a stated rule |
| Reference | `fast(x) == simple(x)` |
| No crash | Only documented exceptions raise |

```python
from collections import Counter
from itertools import pairwise

from hypothesis import given, strategies as st


def dedupe(items: list[int]) -> list[int]:
    """Return unique items in first-seen order."""
    return list(dict.fromkeys(items))


@given(st.lists(st.integers()))
def test_dedupe_twice_changes_nothing(items: list[int]) -> None:
    once = dedupe(items)

    assert dedupe(once) == once


@given(st.lists(st.integers()))
def test_dedupe_keeps_each_value_once(items: list[int]) -> None:
    assert Counter(dedupe(items)) == Counter(set(items))


@given(st.lists(st.integers()))
def test_sorted_matches_reference(items: list[int]) -> None:
    result = sorted(items)

    assert Counter(result) == Counter(items)
    assert all(a <= b for a, b in pairwise(result))
```

## Strategies

Constrain strategies via their parameters rather than filtering heavily with `assume`, which causes Hypothesis to fail when most inputs are discarded.

```python
from dataclasses import dataclass

from hypothesis import assume, given, strategies as st


@dataclass(frozen=True, slots=True)
class Order:
    """Order line item."""

    quantity: int
    price_cents: int
    currency: str


orders = st.builds(
    Order,
    quantity=st.integers(min_value=1, max_value=1000),
    price_cents=st.integers(min_value=0, max_value=1_000_000),
    currency=st.sampled_from(["EUR", "USD"]),
)


@given(orders)
def test_order_total_is_not_negative(order: Order) -> None:
    assert order.quantity * order.price_cents >= 0


@given(st.integers(), st.integers())
def test_divmod_rebuilds_number(a: int, b: int) -> None:
    assume(b != 0)

    quotient, remainder = divmod(a, b)

    assert quotient * b + remainder == a
```

| Strategy | Generates |
|---|---|
| `st.integers(min_value=0, max_value=9)` | Bounded integers |
| `st.floats(allow_nan=False, allow_infinity=False)` | Finite floats |
| `st.text(alphabet="abc", max_size=5)` | Strings |
| `st.lists(st.integers(), min_size=1, unique=True)` | Lists |
| `st.dictionaries(st.text(), st.integers())` | Dicts |
| `st.sampled_from([...])` | Values from a fixed sequence |
| `st.one_of(st.none(), st.integers())` | Values from either strategy |
| `st.builds(Order, ...)` | Class instances |
| `st.from_type(Order)` | Instances inferred from type annotations |
| `st.datetimes(timezones=st.timezones())` | Timezone-aware datetimes |

## Pinned examples

Pin regression inputs with `@example` so past failures execute on subsequent runs, and add `.hypothesis/` to `.gitignore`.

```python
from hypothesis import example, given, strategies as st


@given(st.text())
@example("")
@example("ß")
def test_casefold_twice_changes_nothing(text: str) -> None:
    assert text.casefold().casefold() == text.casefold()
```

## Settings

```python
from hypothesis import given, settings, strategies as st


@settings(max_examples=500, deadline=None)
@given(st.lists(st.integers(), max_size=50))
def test_reverse_twice(items: list[int]) -> None:
    assert list(reversed(list(reversed(items)))) == items
```

- Set `max_examples` to adjust input count from the default 100.
- Set `deadline=None` when uneven runtime trips the 200 ms per-example deadline.
- Register CI profiles in `conftest.py` via `settings.register_profile("ci", max_examples=1000)` and run `uv run pytest --hypothesis-profile=ci`.
- Reproduce a run with `--hypothesis-seed=<seed>`.

## Rules

- Assert invariants of outputs rather than reimplementing the production formula.
- Avoid function-scoped fixtures that expect per-example resets, because fixtures execute once per test rather than once per generated input and trigger Hypothesis health checks.
- Keep individual examples fast since properties run 100+ times.
- On failure, pin the shrunk counterexample with `@example` before fixing the bug.
