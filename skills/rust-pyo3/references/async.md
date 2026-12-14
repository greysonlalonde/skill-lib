# Async

Configure Tokio runtimes, await Python coroutines from Rust, propagate context variables, handle cancellation, and stream values with `pyo3-async-runtimes` 0.30.

## Rust futures to Python awaitables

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

- Futures run on Tokio worker threads detached from the interpreter; call `Python::attach` inside them before touching Python objects.
- Require `Send + 'static` futures returning `PyResult<T>`; clone needed fields out of `&self` before `async move`.
- **Call `future_into_py` inside a running asyncio event loop**; synchronous calls raise `RuntimeError: no running event loop`.
- `future_into_py` returns an `asyncio.Future` that begins executing immediately, before Python awaits it.

## Runtime setup

`pyo3-async-runtimes` initializes a multi-thread Tokio runtime on first use. Customize it inside `#[pymodule_init]` before first use:

```rust
#[pymodule_init]
fn init() {
    let mut builder = tokio::runtime::Builder::new_multi_thread();
    builder.worker_threads(2).enable_all();
    pyo3_async_runtimes::tokio::init(builder);
}
```

- Call `enable_all()` on custom builders so timers and I/O do not panic.
- Access the shared runtime via `pyo3_async_runtimes::tokio::get_runtime()` to spawn background tasks.
- Install an existing crate-owned runtime with `init_with_runtime(&'static Runtime)`, which returns `Err(())` if a runtime is set.
- Enable Tokio's `rt-multi-thread` feature when using a multi-thread builder.

## Awaiting Python from Rust

```rust
/// Await a Python coroutine function from a Tokio task.
#[pyfunction]
fn call_later(py: Python<'_>, make_coroutine: Py<PyAny>) -> PyResult<Bound<'_, PyAny>> {
    pyo3_async_runtimes::tokio::future_into_py(py, async move {
        let future = Python::attach(|py| {
            pyo3_async_runtimes::tokio::into_future(make_coroutine.bind(py).call0()?)
        })?;
        future.await
    })
}
```

- Call the Python coroutine function and `into_future` while attached, then `.await` outside `Python::attach`.
- Attach again to `extract` the awaited `Py<PyAny>` result.
- Awaited Python coroutines execute on the event loop that invoked the `#[pyfunction]`.

## Context variables

`future_into_py` captures the running event loop and copies the active `contextvars` context when called, so Python coroutines awaited from the Rust future see the caller's `ContextVar` values.

To pass the loop and context explicitly, construct `TaskLocals::with_running_loop(py)?.copy_context(py)?` and use `future_into_py_with_locals` and `into_future_with_locals`.

## Cancellation

Cancelling a Python task drops the Rust future at its next `.await`.

- Place cleanup in `Drop`, because code after the `.await` will not execute.
- Insert `.await` checkpoints, such as `tokio::task::yield_now().await`, inside long loops so tasks remain cancellable.
- Abort detached `tokio::spawn` subtasks from a `Drop` guard when cancellation must stop them.

## Streaming with async iterators

```rust
use std::sync::{Arc, Mutex};

use pyo3::exceptions::PyStopAsyncIteration;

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
            let next = tokens.lock().expect("token lock poisoned").next();
            next.ok_or_else(|| PyStopAsyncIteration::new_err(()))
        })
    }
}
```

Consume in Python with `async for tok in TokenStream("a b"): ...`.

- Return `slf` from `__aiter__`.
- Return an awaitable from `__anext__` that raises `PyStopAsyncIteration` when exhausted.
- Wrap stream state in `Arc<Mutex<...>>` to satisfy the `'static` bound on `future_into_py`.

## Native `async fn`

`async fn` on `#[pyfunction]` and `#[pymethods]` requires the `experimental-async` feature and remains experimental:

- Works only under asyncio.
- Stays attached to the interpreter across `.await`.
- Requires `Send + 'static` arguments and return types, disallowing `Bound` parameters.
- Holds `&self` borrows across `.await` until the future completes.

Prefer `future_into_py`.
