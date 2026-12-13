# Stubs for native modules built with PyO3 and maturin

Compiled extensions such as `_native.abi3.so` carry no inline annotations. Ship `.pyi` stubs alongside native modules so type checkers validate imports instead of inferring `Unknown`.

## Stub placement

For mixed Rust and Python packages with `python-source = "python"` and `module-name = "my_pkg._native"` under `[tool.maturin]`:

```text
python/
  my_pkg/
    __init__.py      # re-exports a typed public API
    _native.pyi      # stub for the compiled module
    py.typed         # PEP 561 marker
```

`maturin` packages files under `python-source`, shipping both `.pyi` and `py.typed` inside the wheel.

For pure Rust packages with no `python-source`, place `<module_name>.pyi` at the project root next to `Cargo.toml`. `maturin` bundles the stub and generates `py.typed`.

Keep the native module private as `_native` and re-export a typed public API from `__init__.py`, wrapping awkward native signatures in Python overloads and generics where helpful.

## Generating stubs

```bash
uv run maturin generate-stubs --out python
```

This command writes `python/my_pkg/_native.pyi` using PyO3 feature `experimental-inspect` and a declarative `#[pymodule] mod`. Treat generated output as a starting draft:

- Functions returning `Bound<'_, PyAny>` emit `-> Any`. Annotate the return type in Rust with `#[pyo3(signature = (text) -> "collections.abc.Awaitable[str]")]`.
- Generated stubs omit imports referenced inside string return annotations. Add imports such as `import collections.abc` manually.
- Generated stubs omit re-exported exceptions, drop `__all__`, and append `def __getattr__(name: str) -> Incomplete: ...`. Add the exception class and `__all__`, then remove `__getattr__`.
- Structs deriving `FromPyObject` or `IntoPyObject` emit `Incomplete`. Replace them with `TypedDict` definitions or concrete classes.
- Run stub generation under the oldest supported Python version because emitted syntax depends on the build interpreter.

Hand-write stubs for small modules, or use `pyo3-stub-gen` when driving stub generation from Rust attributes.

## Mapping PyO3 types to stub types

| Rust signature | Parameter stub type | Return stub type |
|---|---|---|
| `String`, `&str` | `str` | `str` |
| `i64`, `u32`, other integers | `int`, or `SupportsIndex` in generated stubs | `int` |
| `f64` | `float` | `float` |
| `bool` | `bool` | `bool` |
| `Option<T>` | `T \| None`, required unless the Rust signature sets `=None` | `T \| None` |
| `Vec<T>` | `Sequence[T]`, accepting lists or tuples and rejecting `str` | `list[T]` |
| `HashMap<K, V>` | `dict[K, V]`, rejecting other mappings | `dict[K, V]` |
| `&[u8]` | `bytes` | N/A |
| `Vec<u8>`, `Cow<[u8]>` | `bytes` | `bytes` |
| `PathBuf` | `str \| os.PathLike[str]` | `str` |
| `PyResult<T>` | N/A | `T`; document raised exceptions in the docstring |
| `#[pyclass] struct Foo` | `Foo` | `Foo` |
| `Bound<'py, PyAny>`, `Py<PyAny>` | `object` | Concrete type, or `object` only when dynamic |
| `pyo3_async_runtimes::tokio::future_into_py` | N/A | `Awaitable[T]` |
| `async fn` with feature `experimental-async` | N/A | `Coroutine[Any, Any, T]` |

These mappings apply to PyO3 0.30. Verify edge cases against the pinned PyO3 version in `Cargo.lock`, because conversion rules evolve across releases.

Stub a `#[pyclass]` like this:

```python
from collections.abc import Sequence
from typing import Self, final


@final
class Agent:
    def __new__(cls, name: str, *, model: str, tools: Sequence[str] = ()) -> Self: ...
    @property
    def name(self) -> str: ...
    def call(self, prompt: str) -> str: ...
```

- `#[new]` defines `__new__`, not `__init__`. Stub it as `__new__` returning `Self` so `stubtest` matches runtime behavior.
- `#[getter]` maps to `@property`, and `#[pyo3(get, set)]` maps to a property with a setter.
- Mark classes `@final` unless the Rust struct specifies `#[pyclass(subclass)]`, because Python cannot subclass them otherwise.
- Unit-variant `#[pyclass]` enums expose one class attribute per variant; field-bearing enums expose one nested subclass per variant.
- Write simple literal defaults directly, such as `None`, `True`, numbers, strings, bytes, and `()`, and use `...` for non-literal defaults.

## Verifying stubs against the runtime

`stubtest` imports the compiled module and checks it against the stub for missing names, mismatched parameter names or kinds, and extra definitions:

```bash
uv run maturin develop --uv
uv run ty check
uv run --with mypy python -m mypy.stubtest my_pkg._native
```

- Run both `ty check` and `stubtest` in CI after building the extension. Static checkers trust `.pyi` files, so only `stubtest` catches drift between compiled code and stubs.
- `--with mypy` runs `stubtest` without adding `mypy` to project dependencies.
- PyO3 populates `__all__` on compiled modules, so include `__all__` in the stub or `stubtest` fails.
