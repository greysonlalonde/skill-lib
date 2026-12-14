# Faster code patterns

Choose data structures, caching, C built-ins, NumPy vectorization, and string builders that deliver real speedups, and skip micro-tweaks with negligible payoff. Ratios reflect Python 3.11, 3.13, and 3.15 measurements on Apple silicon; verify on your own workload.

## High-impact vs. low-impact changes

| Change | Measured gain |
|---|---|
| `x in set` instead of `x in list` at 10,000 items | Over 1000x |
| Index or `dict` lookup instead of nested loops | Scales with input size |
| Caching repeated pure calls | Full cost of repeat calls |
| NumPy instead of Python numeric loops | 10x to 100x |
| `"".join(parts)` instead of `+=` on attributes or globals at 50,000 pieces | Over 100x |
| `"".join(parts)` instead of `+=` on local variables | 1.5x to 1.8x |
| Manually inlining tiny functions in hot loops | 1.3x to 1.45x |
| Comprehensions instead of `append` loops | 1.02x to 1.3x, by body cost |
| `map(builtin, xs)` instead of comprehensions | 1.15x to 1.3x |
| Local aliases for globals or attributes | 1.01x to 1.10x |

## Containers

```python
import timeit

numbers = list(range(10_000))
as_list = numbers
as_set = set(numbers)

list_time = min(timeit.repeat(lambda: 9_999 in as_list, number=200, repeat=3))
set_time = min(timeit.repeat(lambda: 9_999 in as_set, number=200, repeat=3))

assert list_time > 50 * set_time
```

| Need | Use | Avoid |
|---|---|---|
| Membership checks and deduplication | `set` | `x in list` |
| Keyed lookups | `dict` | Scanning lists of pairs |
| Queue pushes and pops at both ends | `collections.deque` | `list.pop(0)`, `list.insert(0, x)` |
| Repeated minimum extraction | `heapq` | Re-sorting after inserts |
| Searching sorted sequences | `bisect` | Linear scans |
| Frequency counting | `collections.Counter` | Manual dict loops |
| Grouping by key | `collections.defaultdict(list)` | Manual `if key not in d` checks |

Replace nested loops over related datasets by indexing one side into a `dict` or `defaultdict` once:

```python
from collections import defaultdict

orders = [(order_id, order_id % 100) for order_id in range(2_000)]
users = list(range(100))


def orders_per_user_slow() -> dict[int, int]:
    return {user: sum(1 for _, owner in orders if owner == user) for user in users}


def orders_per_user() -> dict[int, int]:
    by_owner: defaultdict[int, int] = defaultdict(int)
    for _, owner in orders:
        by_owner[owner] += 1
    return {user: by_owner[user] for user in users}


assert orders_per_user_slow() == orders_per_user()
```

## Hoist invariant work

Move regex compilation, sorting, configuration reads, file parsing, and fixed-length checks out of loops:

```python
import re

lines = [f"user{n}@example.com" for n in range(1000)]
EMAIL = re.compile(r"^[\w.]+@[\w.]+$")


def count_valid() -> int:
    return sum(1 for line in lines if EMAIL.match(line))


assert count_valid() == 1000
```

## Caching

```python
from functools import cache, lru_cache

calls = 0


@cache
def shipping_cost(country: str, weight_kg: int) -> float:
    """Compute shipping cost from country and weight."""
    global calls
    calls += 1
    return weight_kg * (2.5 if country == "US" else 4.0)


for _ in range(100):
    shipping_cost("US", 3)

assert calls == 1
assert shipping_cost.cache_info().hits == 99


@lru_cache(maxsize=1024)
def normalize(name: str) -> str:
    return name.strip().lower()
```

- Cache only pure functions with hashable arguments; pass tuples rather than lists.
- Use `lru_cache(maxsize=N)` when inputs are unbounded because `cache` never evicts.
- Avoid `cache` and `lru_cache` on methods, where they pin instances in memory; use `functools.cached_property` for per-instance derived values.
- Define staleness and eviction rules before adding caches.

## C built-ins

Delegate tight loops to C implementations such as `sum`, `min`, `max`, `any`, `all`, `sorted`, `str.join`, `dict.update`, and `Counter.most_common`:

```python
values = list(range(10_000))

assert sum(values) == 49_995_000
assert min(values) == 0
assert any(value > 9_998 for value in values)
```

- Pass `operator.itemgetter` or `operator.attrgetter` as `key` in `sorted`, `min`, and `max`.
- Prefer `min(items)` over `sorted(items)[0]` and `Counter(items).most_common(k)` over sorting frequency dicts.

## NumPy for numeric arrays

```python
import timeit

import numpy as np

count = 200_000
python_values = list(range(count))
numpy_values = np.arange(count, dtype=np.int64)


def python_dot() -> int:
    return sum(value * value for value in python_values)


def numpy_dot() -> int:
    return int(numpy_values @ numpy_values)


assert python_dot() == numpy_dot()

python_time = min(timeit.repeat(python_dot, number=5, repeat=3))
numpy_time = min(timeit.repeat(numpy_dot, number=5, repeat=3))
assert python_time > 5 * numpy_time
```

- Use vectorized whole-array operations such as `a * b`, `a[a > 0]`, and `a.sum()`, which measured 85x faster on a 200,000-element dot product; Python `for` loops over NumPy arrays measured 2.7x slower than over lists.
- Keep data in NumPy arrays across pipeline stages to avoid repeated conversion overhead.
- For tiny arrays around 100 items, built-in `sum` on Python lists beats `ndarray.sum`.

## Building strings

Collect pieces and call `"".join(parts)` once, or stream directly to files instead of concatenating with `+=`:

```python
import timeit


class Report:
    def __init__(self) -> None:
        self.text = ""


def build_local(count: int) -> int:
    text = ""
    for _ in range(count):
        text += "0123456789"
    return len(text)


def build_attribute(count: int) -> int:
    report = Report()
    for _ in range(count):
        report.text += "0123456789"
    return len(report.text)


def build_join(count: int) -> int:
    return len("".join(["0123456789"] * count))


assert build_local(20_000) == build_attribute(20_000) == build_join(20_000)

local = min(timeit.repeat(lambda: build_local(20_000), number=1, repeat=3))
attribute = min(timeit.repeat(lambda: build_attribute(20_000), number=1, repeat=3))
assert attribute > 5 * local
```

- Repeated `+=` on attributes, globals, or shared references is quadratic, measuring 130x slower at 50,000 appends and 430x slower at 200,000 appends.
- Do not rely on CPython's unshared-local in-place `+=` optimization; `join` remains 1.5x to 1.8x faster.
- Use f-strings for a few interpolated values and `join` for collections.

## Low-yield micro-optimizations

Apply these only when profiling proves the exact line is hot:

- **`map` vs. comprehensions:** `map(builtin, xs)` gains 1.15x to 1.3x, whereas `map(lambda ..., xs)` runs 1.5x slower than a comprehension.
- **Global-to-local aliasing:** Gains 1% to 6% for globals and ~10% for module attributes like `math.sqrt`.
- **Generators vs. lists:** Generators run ~10% slower in `sum`; choose them for memory bounds rather than raw speed.
- **Comprehensions vs. `append` loops:** Gains range from 1.02x to 1.06x when calling functions, 1.1x to 1.3x for arithmetic or filters, and up to 1.65x for pure copies; choose for readability.
- **Manual inlining:** Gains 1.3x to 1.45x on tiny hot-loop helpers; keep helpers unless call overhead dominates the profile.
