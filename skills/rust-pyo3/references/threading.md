# Threading, callbacks, and free-threaded Python

Call Python safely from Rust threads, detach during blocking operations, and target free-threaded CPython.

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
- When calling into Python while holding a `std::sync::Mutex`, lock with `lock_py_attached(py)` from `pyo3::sync::MutexExt` to avoid interpreter deadlocks.
- Use `PyOnceLock` instead of `OnceLock` for one-time initialization to avoid deadlocks.

## Free-threaded Python

- CPython supports free-threaded builds starting in 3.14.
- PyO3 0.28+ enables free-threading by default. Opt out with `#[pymodule(gil_used = true)]` if unsafe code or shared state is not thread-safe; Python re-enables the GIL on import with a `RuntimeWarning`.
- Combine `#[pyclass(frozen)]` with `Mutex` or atomics to stay race-free without the GIL.
- Use `pyo3::sync::critical_section::with_critical_section` when mutating Python objects across multiple steps on free-threaded builds.
- Free-threaded 3.14t cannot load `abi3` wheels and lacks `abi3t`, so build a `cp314t` wheel; from 3.15 onward, a single `abi3t` wheel serves both GIL and free-threaded builds.
