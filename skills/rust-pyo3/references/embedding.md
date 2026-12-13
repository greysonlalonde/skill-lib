# Embedding Python in Rust

Initialize a Python interpreter and execute Python code from Rust binaries or tests using `pyo3` 0.30.1 and Python 3.13.

```toml
# Cargo.toml
[dependencies]
pyo3 = "0.30"
```

```rust
//! Rust program that runs Python.

use pyo3::prelude::*;
use pyo3::types::IntoPyDict;

/// Module importable by embedded Python code.
#[pymodule]
mod host {
    use pyo3::prelude::*;

    /// Add one.
    #[pyfunction]
    fn add_one(x: i64) -> i64 {
        x + 1
    }
}

fn main() -> PyResult<()> {
    pyo3::append_to_inittab!(host);
    Python::initialize();

    Python::attach(|py| {
        let version: String = py.import("sys")?.getattr("version")?.extract()?;
        println!("python {}", version.split_whitespace().next().unwrap_or(""));

        let squares: Vec<i64> = py.eval(c"[i * i for i in range(4)]", None, None)?.extract()?;
        println!("{squares:?}");

        let helpers = PyModule::from_code(
            py,
            c"import host\n\ndef scaled(x, factor=2):\n    return host.add_one(x) * factor\n",
            c"helpers.py",
            c"helpers",
        )?;
        let kwargs = [("factor", 10)].into_py_dict(py)?;
        let value: i64 = helpers.getattr("scaled")?.call((4,), Some(&kwargs))?.extract()?;
        println!("{value}");
        Ok(())
    })
}
```

Expected output: `python 3.13.3`, `[0, 1, 4, 9]`, and `50`.

## Rules

- Call `Python::initialize()` once before the first `Python::attach`, or enable `auto-initialize` so `attach` initializes automatically.
- Register built-in modules with `append_to_inittab!` before calling `Python::initialize()`.
- `Python::initialize()` disables Python's signal handlers, so Ctrl-C will not raise `KeyboardInterrupt`.
- Use `py.eval` for single expressions, `py.run` for statements, and `PyModule::from_code` to compile module source.
- **Never pass untrusted input to `from_code`, `eval`, or `run`.**
- Pass code strings as C string literals `c"..."`, or load files at compile time with `PyModule::from_code(py, c_str!(include_str!("helpers.py")), ...)` using `pyo3::ffi::c_str!`.

## Choosing the interpreter

PyO3 selects the first available interpreter among an active virtual environment, `python`, and `python3`. Override with `PYO3_PYTHON`:

```bash
PYO3_PYTHON=/opt/homebrew/bin/python3.13 cargo run
```

- Inspect detected configuration with `PYO3_PRINT_CONFIG=1 cargo build`.
- Ship the Python shared library alongside binaries or require users to install that Python version at runtime.
- **Set `PYTHONHOME` when embedding a uv-managed Python**, otherwise startup fails with `No module named 'encodings'`:

```bash
export PYO3_PYTHON="$(uv python find 3.13)"
export PYTHONHOME="$("$PYO3_PYTHON" -c 'import sys; print(sys.base_prefix)')"
cargo run
```

- PyPy does not support embedding.

## Python in Rust tests

```rust
#[cfg(test)]
mod tests {
    use pyo3::prelude::*;

    #[test]
    fn sums_with_python() {
        Python::initialize();
        let total: i64 = Python::attach(|py| {
            py.import("builtins")?.getattr("sum")?.call1((vec![1, 2, 3],))?.extract()
        })
        .expect("python call failed");
        assert_eq!(total, 6);
    }
}
```

- Call `Python::initialize()` in tests safely; repeat calls are no-ops once initialized.
- Extension crate tests link against Python because the crate omits the `extension-module` feature.
- Set `crate-type = ["cdylib", "rlib"]` so integration tests under `tests/` can import the crate.
- Export `PYTHONHOME` for `cargo test` when running against a uv-managed Python.
