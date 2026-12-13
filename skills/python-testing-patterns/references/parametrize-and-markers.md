# Parametrize and markers

Run tests across multiple inputs, use built-in subtests, and configure skips, expected failures, and custom markers in pytest 9.

## Parametrize

```python
import pytest


def is_leap(year: int) -> bool:
    """Return True for a leap year."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


@pytest.mark.parametrize(
    ("year", "expected"),
    [
        pytest.param(2024, True, id="divisible-by-4"),
        pytest.param(1900, False, id="century"),
        pytest.param(2000, True, id="divisible-by-400"),
        pytest.param(2023, False, id="odd"),
    ],
)
def test_is_leap(year: int, expected: bool) -> None:
    assert is_leap(year) == expected


@pytest.mark.parametrize("year", [1, 2, 3], ids=["one", "two", "three"])
def test_small_years_are_not_leap(year: int) -> None:
    assert not is_leap(year)
```

- Pass argument names as a tuple of strings and cases as a list or tuple; pytest 9.1 deprecates generators and one-shot iterables.
- Pass `ids`, `indirect`, and `scope` as keyword arguments—enforced since pytest 9.2.
- Assign explicit `id` labels so failure reports stay readable instead of falling back to `title0` and `title1`; with `strict = true`, duplicate IDs fail collection.

## Marks on single cases

```python
import sys

import pytest


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("1", 1, id="digit"),
        pytest.param(" 1 ", 1, id="padded"),
        pytest.param(
            "one",
            1,
            id="word",
            marks=pytest.mark.xfail(
                raises=ValueError, strict=True, reason="words are not parsed"
            ),
        ),
        pytest.param(
            "1",
            1,
            id="windows-only",
            marks=pytest.mark.skipif(sys.platform != "win32", reason="needs Windows"),
        ),
    ],
)
def test_int_parses(text: str, expected: int) -> None:
    assert int(text) == expected
```

## Stacked parametrize

Stacking `@pytest.mark.parametrize` executes the Cartesian product; stack only when combinations matter because case counts multiply rapidly.

```python
import pytest


@pytest.mark.parametrize("base", [2, 10])
@pytest.mark.parametrize("exponent", [0, 1, 2])
def test_power_is_positive(base: int, exponent: int) -> None:
    assert base**exponent > 0
```

## Error cases

Separate valid and invalid inputs into distinct tests instead of adding `if` branches over an `expected_error` column.

```python
import pytest


def parse_ratio(text: str) -> float:
    """Parse a float between 0 and 1 inclusive."""
    value = float(text)
    if not 0 <= value <= 1:
        raise ValueError(f"ratio out of range: {value}")
    return value


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0", 0.0), ("0.5", 0.5), ("1", 1.0)],
)
def test_parse_ratio(text: str, expected: float) -> None:
    assert parse_ratio(text) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("2", "out of range", id="too-large"),
        pytest.param("-1", "out of range", id="negative"),
        pytest.param("half", "could not convert", id="not-a-number"),
    ],
)
def test_parse_ratio_rejects(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_ratio(text)
```

## Subtests

Use pytest 9's built-in `subtests` fixture—replacing `pytest-subtests`—when cases are discovered at runtime, such as files in a directory, so failures report independently without aborting remaining iterations.

```python
from pathlib import Path

import pytest


def test_config_files_end_with_newline(
    subtests: pytest.Subtests, tmp_path: Path
) -> None:
    (tmp_path / "a.toml").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "b.toml").write_text("y = 2\n", encoding="utf-8")

    for path in sorted(tmp_path.glob("*.toml")):
        with subtests.test(path=path.name):
            assert path.read_text(encoding="utf-8").endswith("\n")
```

Note that pytest marks subtests experimental and its report format may evolve.

## `skip` and `skipif`

Always provide a `reason` and inspect skipped tests with `uv run pytest -rs`.

```python
import shutil
import sys

import pytest


@pytest.mark.skipif(sys.platform == "win32", reason="uses POSIX signals")
def test_posix_only() -> None:
    assert sys.platform != "win32"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_git_is_installed() -> None:
    assert shutil.which("git") is not None


def test_optional_dependency() -> None:
    tomllib = pytest.importorskip("tomllib")

    assert tomllib.loads("a = 1") == {"a": 1}
```

## `xfail`

Mark known unfixed bugs with `xfail`; pytest executes marked tests and reports unexpected passes.

```python
import pytest


@pytest.mark.xfail(
    raises=ZeroDivisionError, strict=True, reason="empty input is not handled"
)
def test_mean_of_empty_list() -> None:
    values: list[float] = []

    assert sum(values) / len(values) == 0
```

- Set `strict=True`—or `strict = true` globally—so passing tests fail and prompt removing stale `xfail` markers.
- Pass `raises` to restrict expected failures to one exception type.
- Never mask flaky tests with `xfail`.

## Custom markers

Register custom markers in `pyproject.toml`; strict marker mode rejects unknown markers on tests and in `-m` expressions since pytest 9.2.

```toml
[tool.pytest]
markers = [
    "slow: takes more than one second",
    "integration: needs a running service",
]
```

```python
import pytest


@pytest.mark.slow
def test_large_import() -> None:
    assert sum(range(1_000_000)) == 499_999_500_000
```

```bash
uv run pytest -m slow
uv run pytest -m "not slow and not integration"
```

Override per-test timeouts with `@pytest.mark.timeout(5)` from `pytest-timeout`.

## Marking files or classes

Assign `pytestmark` at module level to mark whole files, or decorate test classes to mark contained methods.

```python
import pytest


pytestmark = [pytest.mark.integration]


@pytest.mark.slow
class TestExport:
    """Export tests."""

    def test_export_joins_rows(self) -> None:
        assert ",".join(["a", "b"]) == "a,b"
```
