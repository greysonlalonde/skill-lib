# Example project

Complete starter project for `pyo3` 0.30.1, `pyo3-async-runtimes` 0.30.0, and `maturin` 1.16.0 targeting Python 3.15 and free-threaded 3.14t with `-X gil=0`.

## Cargo.toml

```toml
[package]
name = "pyo3-test"
version = "0.1.0"
edition = "2024"

[lib]
name = "_native"
crate-type = ["cdylib"]

[dependencies]
pyo3 = { version = "0.30", features = ["abi3", "abi3t", "abi3-py311", "experimental-inspect"] }
pyo3-async-runtimes = { version = "0.30", features = ["tokio-runtime"] }
tokio = { version = "1", features = ["time", "sync"] }
```

## pyproject.toml

```toml
[build-system]
requires = ["maturin>=1.16,<2.0"]
build-backend = "maturin"

[project]
name = "pyo3-test"
version = "0.1.0"
requires-python = ">=3.11"

[tool.maturin]
python-source = "python"
module-name = "pyo3_test._native"

[dependency-groups]
dev = ["pytest", "maturin>=1.16"]

[tool.uv]
cache-keys = [{ file = "pyproject.toml" }, { file = "Cargo.toml" }, { file = "Cargo.lock" }, { file = "src/**/*.rs" }]
```

## python/pyo3_test/__init__.py

```python
"""Test package."""

from pyo3_test._native import *  # noqa: F403
```

## src/lib.rs

```rust
//! Native module for the PyO3 test package.

use pyo3::create_exception;
use pyo3::exceptions::PyException;

create_exception!(_native, AgentError, PyException, "Raised when an agent call fails.");

#[pyo3::pymodule]
mod _native {
    #[pymodule_export]
    use super::AgentError;

    use std::sync::{Arc, Mutex};
    use std::time::Duration;

    use pyo3::exceptions::{PyStopAsyncIteration, PyValueError};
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

    /// Wait on the Tokio runtime and echo text.
    #[pyfunction]
    #[pyo3(signature = (text, delay_ms) -> "collections.abc.Awaitable[str]")]
    fn echo_later(py: Python<'_>, text: String, delay_ms: u64) -> PyResult<Bound<'_, PyAny>> {
        pyo3_async_runtimes::tokio::future_into_py(py, async move {
            tokio::time::sleep(Duration::from_millis(delay_ms)).await;
            Ok(text)
        })
    }

    /// Sum squares with the interpreter detached.
    #[pyfunction]
    fn sum_squares(py: Python<'_>, n: u64) -> u64 {
        py.detach(|| (0..n).map(|i| i * i).sum())
    }

    /// Call a Python callable from a Rust thread once per step.
    #[pyfunction]
    #[pyo3(signature = (on_progress: "collections.abc.Callable[[int], object]", steps) -> "None")]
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

    /// Panic unconditionally to demonstrate `PanicException`.
    #[pyfunction]
    fn will_panic() {
        panic!("boom");
    }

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

        /// Answer a prompt asynchronously.
        fn call<'py>(&self, py: Python<'py>, prompt: String) -> PyResult<Bound<'py, PyAny>> {
            let name = self.name.clone();
            pyo3_async_runtimes::tokio::future_into_py(py, async move {
                tokio::time::sleep(Duration::from_millis(5)).await;
                Ok(format!("{name}: {prompt}"))
            })
        }
    }

    /// Stream tokens with `async for`.
    #[pyclass(frozen)]
    struct TokenStream {
        tokens: Arc<Mutex<std::vec::IntoIter<String>>>,
    }

    #[pymethods]
    impl TokenStream {
        #[new]
        fn new(text: &str) -> Self {
            let tokens: Vec<String> = text.split_whitespace().map(str::to_owned).collect();
            Self { tokens: Arc::new(Mutex::new(tokens.into_iter())) }
        }

        fn __aiter__(slf: Py<Self>) -> Py<Self> {
            slf
        }

        fn __anext__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
            let tokens = Arc::clone(&self.tokens);
            pyo3_async_runtimes::tokio::future_into_py(py, async move {
                tokio::time::sleep(Duration::from_millis(1)).await;
                let next = tokens.lock().expect("token lock poisoned").next();
                next.ok_or_else(|| PyStopAsyncIteration::new_err(()))
            })
        }
    }
}
```

## tests/test_native.py

```python
import asyncio
import sys

import pytest

import pyo3_test as m


def test_sync_and_errors() -> None:
    assert m.count_words("a b c") == 3
    with pytest.raises(ValueError, match="must not be empty"):
        m.count_words("  ")
    with pytest.raises(m.AgentError, match="model unavailable"):
        m.always_fails()
    with pytest.raises(TypeError):
        m.count_words(42)


def test_async_fn_and_class() -> None:
    async def main() -> tuple[str, str]:
        agent = m.Agent("bot")
        return await m.echo_later("hi", 5), await agent.call("hello")
    assert asyncio.run(main()) == ("hi", "bot: hello")
    assert m.Agent("bot").name == "bot"


def test_detach_and_callback_from_thread() -> None:
    assert m.sum_squares(4) == 14
    seen: list[int] = []
    m.run_with_progress(seen.append, 3)
    assert seen == [1, 2, 3]


def test_async_iterator() -> None:
    async def main() -> list[str]:
        return [tok async for tok in m.TokenStream("one two three")]
    assert asyncio.run(main()) == ["one", "two", "three"]


def test_panic_is_base_exception() -> None:
    with pytest.raises(BaseException, match="boom") as info:
        m.will_panic()
    assert not isinstance(info.value, Exception)
    assert type(info.value).__name__ == "PanicException"


def test_runtime() -> None:
    print("python", sys.version.split()[0], "| gil enabled:", getattr(sys, "_is_gil_enabled", lambda: True)())
```
