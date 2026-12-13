# Functions and conversions

Define Python-style signatures, convert between Python and Rust types, derive extractors, and call Python objects from Rust.

## Function signatures

Arguments default to required positional-or-keyword. Override with Python-syntax `#[pyo3(signature = (...))]`:

```rust
#[pyfunction]
#[pyo3(signature = (prompt, /, *, temperature=0.7, stop=None, **options))]
fn complete(
    prompt: &str,
    temperature: f64,
    stop: Option<Vec<String>>,
    options: Option<&Bound<'_, PyDict>>,
) -> String {
    let stops = stop.map_or(0, |s| s.len());
    let extra = options.map_or(0, |o| o.len());
    format!("{prompt}|{temperature}|{stops}|{extra}")
}
```

- Place positional-only names before `/` and keyword-only names after `*`.
- Write default values as Rust expressions such as `role="user".to_owned()`.
- Type `*args` as `&Bound<'_, PyTuple>` and `**kwargs` as `Option<&Bound<'_, PyDict>>`.
- Omit `py: Python<'_>` from the signature attribute.
- Assign `=None` in the signature to make `Option<T>` parameters optional; without it they remain required.

## Arguments and return values

| Python | Rust argument | Rust return |
|---|---|---|
| `str` | `&str`, `String`, `PathBuf` | `String`, `&str` |
| `bytes` | `&[u8]`, `Vec<u8>` | `Vec<u8>`, `Cow<[u8]>` |
| `int`, `float`, `bool` | integer types, `f64`, `bool` | same |
| `list[T]` | `Vec<T>` | `Vec<T>` |
| `dict[K, V]` | `HashMap<K, V>`, `BTreeMap<K, V>` | same |
| `tuple[T, U]` | `(T, U)` | `(T, U)` |
| `T \| None` | `Option<T>` | `Option<T>` |
| any object | `&Bound<'_, PyAny>`, `Py<PyAny>` | `Bound<'py, PyAny>`, `Py<PyAny>` |

- `Vec<T>` accepts lists, tuples, and other sequences while rejecting `str` with `TypeError`.
- `&[u8]` accepts `bytes` only and rejects `bytearray`.
- Convert to Rust types when processing data in Rust or detaching; keep `Bound<'_, PyList>` or `&Bound<'_, PyAny>` for pass-through values to avoid conversion overhead.
- Keep `Bound<'py, T>` on the attached thread; store `Py<T>` in structs and send it across threads.

Accept unions and dict shapes with derive macros:

```rust
/// Union accepting `str | list[str]`.
#[derive(FromPyObject)]
enum Content {
    Text(String),
    Parts(Vec<String>),
}

/// Request options extracted from a dict.
#[derive(FromPyObject)]
struct Options {
    #[pyo3(item)]
    model: String,
    #[pyo3(item, default)]
    max_tokens: Option<u32>,
}

/// Token usage converted to a dict.
#[derive(IntoPyObject)]
struct Usage {
    input_tokens: u32,
    output_tokens: u32,
}
```

- Derived `FromPyObject` enums try variants in declaration order and return the first match.
- Derived `FromPyObject` structs read attributes by default; add `#[pyo3(item)]` to read mapping keys and `#[pyo3(default)]` to avoid `KeyError` on missing keys.
- Derived `IntoPyObject` structs convert to `dict`, and tuple structs convert to `tuple`.
- Annotate derived structs explicitly in `#[pyo3(signature = ...)]` when generating stubs because maturin emits `Incomplete` for them.

## Calling Python

```rust
/// Call `json.dumps(value, sort_keys=True)`.
#[pyfunction]
fn dumps(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
    let kwargs = PyDict::new(py);
    kwargs.set_item(intern!(py, "sort_keys"), true)?;
    py.import(intern!(py, "json"))?
        .call_method(intern!(py, "dumps"), (value,), Some(&kwargs))?
        .extract()
}
```

- Invoke callables with `call0`, `call1`, or `call`, and methods with `call_method0`, `call_method1`, or `call_method`. The `1` variants accept positional arguments; the plain variants also accept keyword arguments.
- Pass positional arguments as Rust tuples, including the trailing comma for single-element tuples such as `(value,)`.
- Intern attribute names, method names, and dict keys on hot paths with `intern!(py, "name")`.
- Check Python types with `value.cast::<PyList>()` instead of `extract`, which constructs a full Python exception on failure.
- Call `py.check_signals()?` inside long Rust loops so Ctrl-C raises `KeyboardInterrupt`.

## Errors and panics

- Return `PyResult<T>`, constructing errors with `PyValueError::new_err(...)`, `PyTypeError`, or custom `create_exception!` types.
- Implement `From<MyError> for PyErr` on domain errors so functions can return `Result<T, MyError>` and propagate with `?`.
- Wrap foreign error types in a newtype with a `From` impl, or translate them with `map_err`.
- Wrong argument types raise `TypeError` before Rust executes.
- Rust panics surface as `pyo3_runtime.PanicException`, which subclasses `BaseException` rather than `Exception` and bypasses `except Exception`. Never use panics for expected failures.
- Never set `panic = "abort"` because a panic terminates the Python interpreter.
