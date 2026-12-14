---
name: rust-pyo3
description: Build Python extension modules from Rust with PyO3 0.30 and maturin 1.16. Covers project layout with uv, declarative modules, functions, exceptions and panics, classes, async with pyo3-async-runtimes, async iterators for streaming, calling Python callbacks from Rust threads, detaching from the interpreter, free-threaded Python, abi3/abi3t/cp314t wheels, stub generation, and CI. Use when writing, reviewing, or building a PyO3 crate, its pyproject.toml or Cargo.toml, or its wheel pipeline.
---

# PyO3 and maturin

Compile Rust crates into Python extension modules and package wheels with maturin.

**Versions, December 2026:** `pyo3` 0.30.1, `pyo3-async-runtimes` 0.30.0, `maturin` 1.16.0, Python 3.11, 3.15, and free-threaded 3.14t.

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

## Core rules

- Omit the `extension-module` Cargo feature; maturin 1.9.4+ sets `PYO3_BUILD_EXTENSION_MODULE` during builds, and enabling the feature breaks `cargo test` linking.
- Configure `[tool.uv] cache-keys` with `pyproject.toml`, `Cargo.toml`, `Cargo.lock`, and `src/**/*.rs` so `uv sync` rebuilds on Rust changes; delete stale `.so` files when switching interpreters or ABIs.
- Use declarative `#[pymodule] mod` syntax, keep the native module private as `_native`, and re-export `create_exception!` types explicitly with `#[pymodule_export]`.
- Never set `panic = "abort"` because Rust panics kill the Python interpreter; return `PyResult<T>` instead of panicking on expected failures.
- Prefer `#[pyclass(frozen)]` with `Mutex` or atomics for mutable state, and implement `__traverse__` and `__clear__` on classes storing `Py<...>`.
- Wrap blocking work such as joins, locks, I/O, and long CPU loops in `py.detach`, use `lock_py_attached(py)` when calling Python under a `std::sync::Mutex`, and use `PyOnceLock` instead of `OnceLock`.
- Prefer `pyo3_async_runtimes::tokio::future_into_py` over `experimental-async` native `async fn`, and call it inside a running asyncio event loop.
- Treat generated `.pyi` stubs as drafts; add missing imports and re-exported exceptions manually, and verify with `ty check` and `mypy.stubtest`.

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| Project layout, `uv` dev loop, and declarative modules | [references/setup.md](references/setup.md) |
| Signatures, conversions, derives, Python calls, errors, and panics | [references/functions-and-conversions.md](references/functions-and-conversions.md) |
| Class options, enums, inheritance, operators, containers, and GC | [references/classes.md](references/classes.md) |
| Tokio async, `async for` streaming, cancellation, and context variables | [references/async.md](references/async.md) |
| Callbacks, Rust threads, detaching, and free-threaded Python | [references/threading.md](references/threading.md) |
| ABI wheels, sdists, Linux/cross-compilation, SBOMs, and publishing | [references/distribution.md](references/distribution.md) |
| Type stub generation and Python/Rust testing | [references/stubs-and-testing.md](references/stubs-and-testing.md) |
| Embedding Python in Rust binaries and tests | [references/embedding.md](references/embedding.md) |
| NumPy, serde/pythonize, logging, `anyhow`, and optional conversions | [references/ecosystem.md](references/ecosystem.md) |
| Complete starter project | [references/example-project.md](references/example-project.md) |
| Full API patterns module and pytest suite | [references/api-patterns.md](references/api-patterns.md) |

## External documentation

- PyO3 guide: https://pyo3.rs
- PyO3 migration guide: https://pyo3.rs/latest/migration.html
- maturin guide: https://www.maturin.rs
