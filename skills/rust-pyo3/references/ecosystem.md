# Ecosystem crates

Integrate PyO3 0.30 with NumPy, serde, logging, `anyhow`, and optional Rust type conversions.

Examples target `pyo3` 0.30.1, `numpy` 0.30.0, `pythonize` 0.30.0, and `pyo3-log` 0.13.5 on Python 3.11, 3.15, and free-threaded 3.14t.

Pin `numpy` and `pythonize` to the same minor version as `pyo3` to prevent duplicate `pyo3` crate versions in the dependency graph.

```toml
[dependencies]
anyhow = "1"
log = "0.4"
numpy = "0.30"
pyo3 = { version = "0.30", features = ["abi3", "abi3t", "abi3-py311", "anyhow"] }
pyo3-log = "0.13"
pythonize = "0.30"
serde = { version = "1", features = ["derive"] }
```

## NumPy

```rust
use numpy::{PyArray1, PyReadonlyArray1};

/// Sum a NumPy array without copying.
#[pyfunction]
fn array_sum(values: PyReadonlyArray1<'_, f64>) -> f64 {
    values.as_array().sum()
}

/// Return a new NumPy array.
#[pyfunction]
fn ramp(py: Python<'_>, n: usize) -> Bound<'_, PyArray1<f64>> {
    PyArray1::from_vec(py, (0..n).map(|i| i as f64).collect())
}
```

- Borrow NumPy memory with `PyReadonlyArray1<f64>` and obtain a zero-copy `ndarray` view with `as_array()`.
- Match dtypes strictly: passing an `int64` array to an `f64` parameter raises `TypeError`. Convert in Python with `arr.astype(np.float64)` or accept `Vec<f64>` to copy and convert.
- Move a `Vec` into a NumPy array without copying via `PyArray1::from_vec`.
- `numpy` works under `abi3`; add `numpy` to `project.dependencies` so Python installs it.

## serde with pythonize

```rust
use pythonize::{depythonize, pythonize};
use serde::{Deserialize, Serialize};

/// Request settings.
#[derive(Serialize, Deserialize)]
struct Settings {
    model: String,
    temperature: f64,
    stop: Vec<String>,
}

/// Convert a dict to a serde struct and back.
#[pyfunction]
fn normalize<'py>(py: Python<'py>, settings: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
    let mut settings: Settings = depythonize(settings)?;
    settings.temperature = settings.temperature.clamp(0.0, 2.0);
    Ok(pythonize(py, &settings)?)
}
```

- Convert Python dicts, lists, and scalars to `Deserialize` types with `depythonize` and write `Serialize` types back with `pythonize`.
- Missing or mistyped fields raise Python exceptions naming the offending field.
- Use `pythonize` for types with existing serde derives; for Python-only boundary types, prefer `#[derive(FromPyObject)]` and `#[derive(IntoPyObject)]` without adding a dependency.
- PyO3's built-in `serde` feature differs: it enables `Serialize` and `Deserialize` on structs holding `Py<T>`.

## Logging

```rust
#[pymodule_init]
fn init() {
    pyo3_log::init();
}

/// Emit one record to Python's `logging` module.
#[pyfunction]
fn log_hello() {
    log::info!("hello from rust");
}
```

- Forward `log` crate records to Python `logging` with `pyo3_log::init()`, letting Python control levels, formatting, and handlers.
- **Logger names use dotted Rust module paths**, such as `_native._native`, rather than the Python package name. Configure that logger name in Python or pass `target: "my_pkg"` in log macros.
- Configure Python logging before the first Rust log call because `pyo3-log` caches logger levels.
- Keep logging out of detached hot loops because log calls attach to the interpreter.
- Use `pyo3-pylogger` for the reverse direction, forwarding Python log records to Rust.

## anyhow and eyre

```rust
use anyhow::Context;

/// Parse a port; convert `anyhow::Error` into `RuntimeError`.
#[pyfunction]
fn parse_port(text: &str) -> anyhow::Result<u16> {
    text.parse::<u16>().with_context(|| format!("bad port {text:?}"))
}
```

- Enable PyO3's `anyhow` or `eyre` feature to return `anyhow::Result<T>` or `eyre::Result<T>`, converting failures into `RuntimeError` with their context messages.
- For errors that Python callers distinguish programmatically, define custom exceptions and implement `From<MyError> for PyErr` instead.

## Conversion features

Enable optional PyO3 features to add conversions for external crate types:

| Feature | Rust types | Python types |
|---|---|---|
| `chrono`, `chrono-tz`, `jiff-02`, `time` | date, time, and zone types | `datetime` types |
| `uuid` | `Uuid` | `uuid.UUID` |
| `rust_decimal`, `bigdecimal` | `Decimal`, `BigDecimal` | `decimal.Decimal` |
| `num-bigint` | `BigInt`, `BigUint` | `int` |
| `num-complex`, `num-rational` | `Complex`, `Ratio` | `complex`, `fractions.Fraction` |
| `bytes` | `Bytes` | `bytes` |
| `indexmap`, `hashbrown` | map and set types | `dict`, `set` |
| `smallvec` | `SmallVec` | `list` |
| `either` | `Either<L, R>` | union of `L` and `R` |

Without optional features, `std::time::SystemTime` converts to `datetime.datetime` and `std::time::Duration` converts to `datetime.timedelta`.

Other PyO3 features:

- `multiple-pymethods`: allow multiple `#[pymethods]` blocks per class.
- `parking_lot`, `lock_api`, `arc_lock`: provide `lock_py_attached` for those lock types.
- `py-clone`: implement `Clone` on `Py<T>`; prefer `clone_ref(py)`.
- `auto-initialize`: initialize the interpreter automatically on `Python::attach` in embedding binaries.
