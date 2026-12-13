---
name: rust-pyo3
description: Build Python extension modules from Rust with PyO3 0.30 and maturin 1.16. Covers project layout with uv, declarative modules, functions, exceptions and panics, classes, async with pyo3-async-runtimes, async iterators for streaming, calling Python callbacks from Rust threads, detaching from the interpreter, free-threaded Python, abi3/abi3t/cp314t wheels, stub generation, and CI. Use when writing, reviewing, or building a PyO3 crate, its pyproject.toml or Cargo.toml, or its wheel pipeline.
---

# PyO3 and maturin

Compile Rust crates into Python extension modules and package wheels with maturin.

**Versions, December 2026:** `pyo3` 0.30.1, `pyo3-async-runtimes` 0.30.0, `maturin` 1.16.0, Python 3.11, 3.15, and free-threaded 3.14t.

## References

Read the file for the task at hand.

| File | Read when |
|---|---|
| [references/functions-and-conversions.md](references/functions-and-conversions.md) | Writing signatures, converting types, or calling Python |
| [references/classes.md](references/classes.md) | Configuring class options, enums, inheritance, operators, containers, or GC |
| [references/async.md](references/async.md) | Streaming with `async for`, configuring Tokio, awaiting Python, cancellation, or context variables |
| [references/distribution.md](references/distribution.md) | Building sdists, Linux wheels, cross-compilation, metadata, SBOMs, or publishing |
| [references/embedding.md](references/embedding.md) | Running Python inside Rust programs or Rust tests |
| [references/ecosystem.md](references/ecosystem.md) | Integrating NumPy, serde, logging, `anyhow`, and optional conversions |
| [references/example-project.md](references/example-project.md) | Viewing a complete project with module, errors, async, streaming, and callbacks |
| [references/api-patterns.md](references/api-patterns.md) | Viewing a full module covering signatures, conversions, classes, and enums |

## Current API names

Replace removed or deprecated PyO3 APIs with these current equivalents:

| Old | Current | Since |
|---|---|---|
| `Py<T>::clone()` | `clone_ref(py)` | 0.22 |
| `Python::with_gil` | `Python::attach` | 0.26 |
| `py.allow_threads` | `py.detach` | 0.26 |
| `PyObject` | `Py<PyAny>` | 0.26 |
| `GILOnceCell` | `PyOnceLock` | 0.26 |
| `.downcast()`, `DowncastError` | `.cast()`, `CastError` | 0.27 |
| `impl FromPyObject<'py>` with `extract_bound` | `impl FromPyObject<'_, 'py>` with `type Error` and `extract` | 0.27 |
| `#[pymodule(gil_used = false)]` to allow free-threading | Default; opt out with `gil_used = true` | 0.28 |
| `#[new] fn new() -> (Self, Base)` | `PyClassInitializer::from(Base).add_subclass(Self)` | 0.29 |
| Cargo feature `generate-import-lib` | Remove; no longer needed | 0.29 |
| `#[pyclass] #[derive(Clone)]` auto-implementing `FromPyObject` | Opt in with `#[pyclass(from_py_object)]` | 0.30 |
| `PyBuffer::as_slice` / `as_mut_slice` | `copy_to_slice` / `copy_from_slice` | 0.30 |

Do not add the `extension-module` Cargo feature. maturin 1.9.4+ sets `PYO3_BUILD_EXTENSION_MODULE` during builds; enabling the feature causes `cargo test` link failures.

## Project layout

```text
Cargo.toml
pyproject.toml
src/lib.rs                  # Rust module "_native"
python/my_pkg/__init__.py   # Python wrapper re-exporting _native
python/my_pkg/py.typed
```

```toml
# Cargo.toml
[package]
name = "my-pkg"
version = "0.1.0"
edition = "2024"
rust-version = "1.85"

[lib]
name = "_native"
crate-type = ["cdylib"]

[dependencies]
pyo3 = { version = "0.30", features = ["abi3", "abi3t", "abi3-py311", "experimental-inspect"] }
pyo3-async-runtimes = { version = "0.30", features = ["tokio-runtime"] }
tokio = { version = "1", features = ["time", "sync"] }
```

```toml
# pyproject.toml
[build-system]
requires = ["maturin>=1.16,<2.0"]
build-backend = "maturin"

[project]
name = "my-pkg"
requires-python = ">=3.11"

[tool.maturin]
python-source = "python"
module-name = "my_pkg._native"

[tool.uv]
# Rebuild the extension on `uv sync` when Rust sources change
cache-keys = [
  { file = "pyproject.toml" },
  { file = "Cargo.toml" },
  { file = "Cargo.lock" },
  { file = "src/**/*.rs" },
]
```

- Keep the native module private as `_native` and re-export public symbols from `__init__.py` so pure-Python helpers and typed wrappers have a clear home.
- Match `lib.name`, the final segment of `module-name`, and the `#[pymodule]` identifier; mismatches raise `ImportError: dynamic module does not define module export function`.
- Set `rust-version` so Cargo reports a clear error on older toolchains.
- When scaffolding with `uv init --lib --build-backend maturin`, replace the generated PyO3 0.28 / `extension-module` / `abi3-py39` dependency line with the one above.

## Dev loop

- Build and install with `uv sync`. **Without `cache-keys`, uv rebuilds only when `pyproject.toml` changes and ignores Rust edits.** Because `cache-keys` replaces uv's defaults, keep `pyproject.toml` in the list.
- Force rebuilds with `uv sync --reinstall-package my-pkg`, or run `uv run maturin develop --uv` for faster iteration.
- Run `maturin develop` through `uv run` so an inherited `VIRTUAL_ENV` from another project does not receive the build; without `VIRTUAL_ENV` or `CONDA_PREFIX`, maturin targets the nearest `.venv`.
- **Delete stale `.so` files in `python/my_pkg/` when switching interpreters or ABIs.** Python tries `abi3` files before `abi3t`, so a stale `.abi3.so` shadows a fresh `abi3t` build and breaks imports on free-threaded 3.14.

## Modules

```rust
use pyo3::create_exception;
use pyo3::exceptions::PyException;

create_exception!(_native, AgentError, PyException, "Raised when an agent call fails.");

#[pyo3::pymodule]
mod _native {
    #[pymodule_export]
    use super::AgentError;

    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    /// Count words. Raise ValueError on empty input.
    #[pyfunction]
    fn count_words(text: &str) -> PyResult<usize> {
        if text.trim().is_empty() {
            return Err(PyValueError::new_err("text must not be empty"));
        }
        Ok(text.split_whitespace().count())
    }

    /// Fail with the module's custom exception type.
    #[pyfunction]
    fn always_fails() -> PyResult<()> {
        Err(AgentError::new_err("model unavailable"))
    }
}
```

- Use the declarative `#[pymodule] mod` syntax, which stub generation requires.
- Place `#[pyfunction]` and `#[pyclass]` items inside the module for automatic export and correct `__module__` attributes.
- Export constants with `#[pymodule_export] const NAME: T = ...;`.
- **Define exceptions with `create_exception!` outside the module and re-export them with `#[pymodule_export] use super::AgentError;`** because exceptions are not exported automatically.
- Write doc comments as Python docstrings.
- Run initialization in a `#[pymodule_init]` function taking no arguments or only `py: Python<'_>` when not adding module attributes; taking the module parameter produces incomplete stubs.

## Functions and conversions

- Arguments default to required positional-or-keyword. Override with Python-syntax `#[pyo3(signature = (prompt, /, *, temperature=0.7, stop=None, **options))]`. `Option<T>` arguments remain required unless assigned `=None` in the signature.
- `&str`, `String`, integers, `f64`, `bool`, `Vec<T>`, `HashMap<K, V>`, tuples, and `Option<T>` convert both ways. `&[u8]` accepts `bytes`, and `Vec<u8>` returns `bytes`.
- `Vec<T>` accepts lists, tuples, and other sequences while rejecting `str`.
- Keep `&Bound<'_, PyAny>` or `Bound<'_, PyList>` for pass-through values; convert to Rust types when processing data in Rust or detaching.
- Keep `Bound<'py, T>` on the attached thread; store `Py<T>` in structs and send it across threads.
- Derive `FromPyObject` on enums to accept unions such as `str | list[str]`, and on structs to read attributes or dict keys with `#[pyo3(item)]`. Derive `IntoPyObject` to convert structs into dicts.
- Invoke Python callables with `call0`, `call1`, `call`, and `call_method*`, passing positional arguments as a Rust tuple such as `(value,)`.
- Call `py.check_signals()?` inside long Rust loops so Ctrl-C interrupts execution.

## Errors and panics

- Return `PyResult<T>`, constructing errors with `PyValueError::new_err(...)`, `PyTypeError`, or custom `create_exception!` types.
- Implement `From<MyError> for PyErr` on domain errors so functions can return `Result<T, MyError>` and propagate with `?`.
- Wrap foreign error types in a newtype with a `From` impl, or translate them with `map_err`.
- Wrong argument types raise `TypeError` before Rust executes.
- Rust panics surface as `pyo3_runtime.PanicException`, which subclasses `BaseException` rather than `Exception` and bypasses `except Exception`. Never use panics for expected failures.
- Never set `panic = "abort"` because a panic terminates the Python interpreter.

## Classes

```rust
/// Chat model handle.
#[pyclass(frozen)]
struct Agent {
    name: String,
}

#[pymethods]
impl Agent {
    #[new]
    fn new(name: String) -> Self {
        Self { name }
    }

    /// Agent name.
    #[getter]
    fn name(&self) -> &str {
        &self.name
    }
}
```

- Make `#[pyclass]` types `Send + Sync` so Python can share instances across threads.
- Prefer `#[pyclass(frozen)]` for `&self`-only methods, zero runtime borrow checks, and free-threading safety; store mutable state behind `Mutex` or atomics.
- Read frozen instances from any thread without a `Python` token via `Py::get()`.
- Non-frozen classes enforce runtime borrow checks; concurrent `&mut self` access raises `RuntimeError: Already borrowed`.
- When calling into Python while holding a `std::sync::Mutex`, lock with `lock_py_attached(py)` from `pyo3::sync::MutexExt` to avoid interpreter deadlocks.
- Define constructors with `#[new]` and generate common dunder methods with `get_all`, `eq`, `ord`, `hash`, `str`, `from_py_object`, and `subclass`.
- **Implement `__traverse__` and `__clear__` on classes storing `Py<...>`** so garbage collection breaks reference cycles.
- Unit-variant `#[pyclass]` enums map to a class with per-variant attributes; field-bearing enums map to a base class with matchable per-variant subclasses.
- Handle negative indices manually in `__getitem__` because `obj[-1]` passes `-1`.

## Async

Use `pyo3-async-runtimes` to return Tokio-backed Python awaitables:

```rust
/// Wait on the Tokio runtime and echo text.
#[pyfunction]
fn echo_later(py: Python<'_>, text: String, delay_ms: u64) -> PyResult<Bound<'_, PyAny>> {
    pyo3_async_runtimes::tokio::future_into_py(py, async move {
        tokio::time::sleep(std::time::Duration::from_millis(delay_ms)).await;
        Ok(text)
    })
}
```

- Require `Send + 'static` futures; clone needed fields out of `&self` before `async move`.
- Place cancellation cleanup in `Drop`, because cancelling a Python task drops the Rust future at its next `.await`.
- Call `future_into_py` inside a running asyncio event loop; calling it from synchronous code raises `RuntimeError`.
- Prefer `future_into_py` over `experimental-async` native `async fn`, which works only under asyncio and stays attached across `.await`.

## Callbacks and threads

```rust
/// Call a Python callable from a Rust thread once per step.
#[pyfunction]
fn run_with_progress(py: Python<'_>, on_progress: Py<PyAny>, steps: u32) -> PyResult<()> {
    py.detach(|| {
        std::thread::spawn(move || {
            Python::attach(|py| -> PyResult<()> {
                for step in 1..=steps {
                    on_progress.call1(py, (step,))?;
                }
                Ok(())
            })
        })
        .join()
        .expect("progress thread panicked")
    })
}

/// Sum squares with the interpreter detached.
#[pyfunction]
fn sum_squares(py: Python<'_>, n: u64) -> u64 {
    py.detach(|| (0..n).map(|i| i * i).sum())
}
```

- Store Python callables as owned, `Send` `Py<PyAny>` values.
- Duplicate `Py<T>` handles with `clone_ref(py)`; `Clone` via `py-clone` panics on detached threads.
- Call `Python::attach` on Rust-spawned threads before touching Python objects; `Python` tokens cannot cross threads.
- **Detach while blocking.** Wrap thread joins, locks, I/O, and long CPU work in `py.detach` to avoid deadlocks and stalls on both GIL and free-threaded builds.
- Use `PyOnceLock` instead of `OnceLock` for one-time initialization to avoid deadlocks.

## Free-threaded Python

- CPython supports free-threaded builds starting in 3.14.
- PyO3 0.28+ enables free-threading by default. Opt out with `#[pymodule(gil_used = true)]` if unsafe code or shared state is not thread-safe; Python re-enables the GIL on import with a `RuntimeWarning`.
- Combine `#[pyclass(frozen)]` with `Mutex` or atomics to stay race-free without the GIL.
- Free-threaded 3.14t cannot load `abi3` wheels and lacks `abi3t`, so build a `cp314t` wheel; from 3.15 onward, a single `abi3t` wheel serves both GIL and free-threaded builds.

## Wheels and ABIs

With features `abi3`, `abi3t`, and `abi3-py311`, the build interpreter determines the wheel tag:

| Build interpreter | Wheel | Runs on |
|---|---|---|
| Python 3.11 to 3.14 | `cp311-abi3` | GIL builds 3.11+ |
| Python 3.15+ | `cp315-abi3.abi3t` | GIL and free-threaded 3.15+ |
| Python 3.14t | `cp314-cp314t` | Free-threaded 3.14 only |

Run three builds to cover supported Python versions:

```bash
uv run maturin build --release -i python3.11 -o dist
uv run maturin build --release -i python3.14t -o dist
uv run maturin build --release -i python3.15 -o dist
```

- Require maturin 1.14+ for `abi3t` wheels.
- Generate a cross-platform workflow with `maturin generate-ci github > .github/workflows/CI.yml`, which uses `PyO3/maturin-action@v1` for Linux, musllinux, Windows, and macOS and builds `abi3` and `3.14t` wheels; add a `-i python3.15` build for `abi3t`.
- Configure CI generation in `pyproject.toml` rather than deprecated CLI flags:

```toml
[tool.maturin.generate-ci.github]
pytest = true
trusted-publishing = true
```

Setting `trusted-publishing = true` configures the release job to run `uv publish --trusted-publishing always` without an API token.

## Type stubs

```bash
uv run maturin generate-stubs --out python       # Write python/my_pkg/_native.pyi
uv run maturin build --release --generate-stubs  # Embed .pyi in the wheel
```

- Enable PyO3's `experimental-inspect` feature and use declarative modules for stub generation.
- `generate-stubs` writes files in package layout under `--out`; `--out python` places the stub beside `__init__.py`.
- Doc comments become stub docstrings, `#[new]` becomes `__new__`, and integer parameters map to `SupportsIndex`.
- Annotate `future_into_py` returns and callable parameters in `#[pyo3(signature = ...)]`—such as `#[pyo3(signature = (text, delay_ms) -> "collections.abc.Awaitable[str]")]` and `on_progress: "collections.abc.Callable[[int], object]"`—otherwise they emit `Any`.
- **Add missing imports manually to generated stubs**, such as `import collections.abc`, because maturin omits imports referenced in signature annotations, causing `ty` `unresolved-reference` errors and `stubtest` failures.
- **Fix re-exported exceptions manually:** re-exported exceptions drop `__all__` and emit `def __getattr__(name: str) -> Incomplete: ...`; add the exception class and `__all__` by hand and delete `__getattr__`.
- Generate stubs using the oldest supported Python version.
- Treat generated stubs as drafts and verify them in CI with `uv run ty check` and `uv run --with mypy python -m mypy.stubtest my_pkg._native`; `stubtest` validates stubs against compiled modules without adding `mypy` as a project dependency.

## Testing

- Test pure Rust logic with `cargo test` by isolating business logic from Python types so unit tests need no interpreter.
- Test the built extension with `uv run pytest`, covering exception types and messages, `async for` streams, and threaded callbacks.
- Test free-threaded execution with `python3.14t -X gil=0 -m pytest`.

## External documentation

- PyO3 guide: https://pyo3.rs
- PyO3 migration guide: https://pyo3.rs/latest/migration.html
- maturin guide: https://www.maturin.rs
