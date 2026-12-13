# Type stubs and testing

Generate, hand-tune, and verify `.pyi` stubs with `maturin`, and test both Rust logic and Python bindings.

## Stub placement and generation

For mixed Rust and Python layouts with `python-source = "python"` and `module-name = "my_pkg._native"`, keep `_native.pyi` and a PEP 561 `py.typed` marker alongside `__init__.py` under `python/my_pkg/`. For pure Rust layouts with no `python-source`, place `<module_name>.pyi` next to `Cargo.toml`; `maturin` bundles the stub and generates `py.typed`.

```bash
uv run maturin generate-stubs --out python       # Write python/my_pkg/_native.pyi
uv run maturin build --release --generate-stubs  # Embed .pyi in the wheel
```

- Enable PyO3 feature `experimental-inspect` and use declarative `#[pymodule] mod` syntax for stub generation.
- `generate-stubs` writes files in package layout under `--out`; `--out python` places the stub beside `__init__.py`.
- Annotate `future_into_py` returns and callable parameters in `#[pyo3(signature = ...)]`, such as `#[pyo3(signature = (text, delay_ms) -> "collections.abc.Awaitable[str]")]` and `on_progress: "collections.abc.Callable[[int], object]"`, so generated stubs avoid `Any`.
- **Add missing imports manually**, such as `import collections.abc`, because `maturin` omits imports referenced in signature annotations, causing `ty` `unresolved-reference` errors and `stubtest` failures.
- **Fix re-exported exceptions manually:** re-exported exceptions drop `__all__` and emit `def __getattr__(name: str) -> Incomplete: ...`. Add the exception class and `__all__`, then delete `__getattr__`.
- Replace `Incomplete` emitted for structs deriving `FromPyObject` or `IntoPyObject` with `TypedDict` definitions or concrete classes.
- Run stub generation under the oldest supported Python version because emitted syntax depends on the build interpreter.
- Hand-write stubs for small modules, or use `pyo3-stub-gen` when driving stub generation from Rust attributes.

## Mapping PyO3 types to stub types

| Rust signature | Parameter stub type | Return stub type |
|---|---|---|
| `String`, `&str` | `str` | `str` |
| `i64`, `u32`, other integers | `int`, or `SupportsIndex` in generated stubs | `int` |
| `f64` | `float` | `float` |
| `bool` | `bool` | `bool` |
| `Option<T>` | `T \| None`, required unless Rust sets `=None` | `T \| None` |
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

Stub `#[pyclass]` types with `__new__` and `@final`:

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

- Stub `#[new]` as `__new__` returning `Self` rather than `__init__` so `stubtest` matches runtime behavior.
- Map `#[getter]` to `@property` and `#[pyo3(get, set)]` to a property with a setter.
- Mark classes `@final` unless the Rust struct specifies `#[pyclass(subclass)]`.
- Stub unit-variant `#[pyclass]` enums as class attributes and field-bearing enums as nested subclasses.
- Write simple literal defaults directly, such as `None`, `True`, numbers, strings, bytes, and `()`, and use `...` for non-literal defaults.

## Verifying stubs against the runtime

```bash
uv run maturin develop --uv
uv run ty check
uv run --with mypy python -m mypy.stubtest my_pkg._native
```

- Run both `ty check` and `stubtest` in CI after building the extension so runtime drift fails checks.
- `--with mypy` runs `stubtest` without adding `mypy` to project dependencies.
- Include `__all__` in the stub because PyO3 sets `__all__` on compiled modules and `stubtest` fails when it is missing.

## Testing

- Test pure Rust logic with `cargo test` by isolating business logic from Python types so unit tests need no interpreter.
- Test the built extension with `uv run pytest`, covering exception types and messages, `async for` streams, and threaded callbacks.
- Test free-threaded execution with `python3.14t -X gil=0 -m pytest`.
