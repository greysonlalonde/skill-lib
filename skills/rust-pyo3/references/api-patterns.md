# API patterns

Reference module demonstrating signatures, conversions, class options, enums, garbage collection, Python calls, signals, error conversion, awaiting Python coroutines, and cancellation.

Targets `pyo3` 0.30.1, `pyo3-async-runtimes` 0.30.0, and `maturin` 1.16.0 on Python 3.11, 3.15, and free-threaded 3.14t with `-X gil=0`. Use the `Cargo.toml` and `pyproject.toml` from [example-project.md](example-project.md) with package name `pyo3-patterns`.

## src/lib.rs

```rust
//! Native module for the PyO3 patterns test package.

#[pyo3::pymodule]
mod _native {
    use std::collections::HashMap;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::time::Duration;

    use pyo3::exceptions::{PyKeyError, PyValueError};
    use pyo3::gc::PyVisit;
    use pyo3::intern;
    use pyo3::prelude::*;
    use pyo3::types::{PyDict, PyList, PyTuple, PyType};
    use pyo3::PyTraverseError;

    /// Build a request line with positional-only `prompt` and keyword-only options.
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

    /// Join positional arguments.
    #[pyfunction]
    #[pyo3(signature = (*parts))]
    fn join(parts: &Bound<'_, PyTuple>) -> PyResult<String> {
        let parts: Vec<String> = parts.extract()?;
        Ok(parts.join(" "))
    }

    /// Union accepting `str | list[str]`.
    #[derive(FromPyObject)]
    enum Content {
        Text(String),
        Parts(Vec<String>),
    }

    /// Count parts in message content; empty text has zero parts.
    #[pyfunction]
    fn part_count(content: Content) -> usize {
        match content {
            Content::Text(text) => usize::from(!text.is_empty()),
            Content::Parts(parts) => parts.len(),
        }
    }

    /// Request options extracted from a dict.
    #[derive(FromPyObject)]
    struct Options {
        #[pyo3(item)]
        model: String,
        #[pyo3(item, default)]
        max_tokens: Option<u32>,
    }

    /// Format request options.
    #[pyfunction]
    fn describe(options: Options) -> String {
        format!("{}:{}", options.model, options.max_tokens.unwrap_or(0))
    }

    /// Token usage converted to a dict.
    #[derive(IntoPyObject)]
    struct Usage {
        input_tokens: u32,
        output_tokens: u32,
    }

    /// Return token usage as a dict.
    #[pyfunction]
    fn usage() -> Usage {
        Usage { input_tokens: 3, output_tokens: 5 }
    }

    /// Return a dict built from a HashMap.
    #[pyfunction]
    fn headers() -> HashMap<String, String> {
        HashMap::from([("accept".to_owned(), "json".to_owned())])
    }

    /// Sum bytes without copying.
    #[pyfunction]
    fn checksum(data: &[u8]) -> u32 {
        data.iter().map(|b| u32::from(*b)).sum()
    }

    /// Return the first item, or None for an empty list.
    #[pyfunction]
    fn first(items: Vec<i64>) -> Option<i64> {
        items.first().copied()
    }

    /// Name the container type without converting it.
    #[pyfunction]
    fn kind(value: &Bound<'_, PyAny>) -> &'static str {
        if value.cast::<PyList>().is_ok() {
            "list"
        } else if value.cast::<PyDict>().is_ok() {
            "dict"
        } else {
            "other"
        }
    }

    /// Message role.
    #[pyclass(frozen, eq, eq_int, hash)]
    #[derive(Clone, Copy, PartialEq, Eq, Hash)]
    enum Role {
        User,
        Assistant,
    }

    /// Stream event.
    #[pyclass(frozen)]
    enum Event {
        Token { text: String },
        Done { reason: String },
    }

    /// Return events of a short stream.
    #[pyfunction]
    fn events() -> Vec<Event> {
        vec![Event::Token { text: "hi".to_owned() }, Event::Done { reason: "stop".to_owned() }]
    }

    /// Chat message.
    #[pyclass(frozen, eq, ord, hash, get_all, str = "{role}: {text}", from_py_object)]
    #[derive(Clone, PartialEq, Eq, PartialOrd, Hash)]
    struct Message {
        role: String,
        text: String,
    }

    #[pymethods]
    impl Message {
        #[classattr]
        const MAX_LEN: usize = 4096;

        #[new]
        #[pyo3(signature = (text, role="user".to_owned()))]
        fn new(text: String, role: String) -> Self {
            Self { role, text }
        }

        /// Build a system message.
        #[staticmethod]
        fn system(text: String) -> Self {
            Self { role: "system".to_owned(), text }
        }

        /// Build a message from a `(role, text)` pair.
        #[classmethod]
        fn from_pair(_cls: &Bound<'_, PyType>, pair: (String, String)) -> Self {
            Self { role: pair.0, text: pair.1 }
        }

        fn __repr__(&self) -> String {
            format!("Message({:?}, role={:?})", self.text, self.role)
        }

        fn __len__(&self) -> usize {
            self.text.len()
        }
    }

    /// Borrow the Rust value of a class argument.
    #[pyfunction]
    fn shout(message: &Message) -> String {
        message.text.to_uppercase()
    }

    /// Take a class argument by value using `from_py_object` and `Clone`.
    #[pyfunction]
    fn into_text(message: Message) -> String {
        message.text
    }

    /// Mutable counter.
    #[pyclass]
    struct Counter {
        #[pyo3(get, set)]
        value: i64,
    }

    #[pymethods]
    impl Counter {
        #[new]
        fn new() -> Self {
            Self { value: 0 }
        }

        /// Increment by one and return the new value.
        fn bump(&mut self) -> i64 {
            self.value += 1;
            self.value
        }
    }

    /// Python object holder participating in garbage collection.
    #[pyclass]
    struct Holder {
        callback: Option<Py<PyAny>>,
    }

    #[pymethods]
    impl Holder {
        #[new]
        fn new(callback: Py<PyAny>) -> Self {
            Self { callback: Some(callback) }
        }

        fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
            visit.call(&self.callback)
        }

        fn __clear__(&mut self) {
            self.callback = None;
        }
    }

    /// Call `json.dumps(value, sort_keys=True)`.
    #[pyfunction]
    fn dumps(py: Python<'_>, value: &Bound<'_, PyAny>) -> PyResult<String> {
        let kwargs = PyDict::new(py);
        kwargs.set_item(intern!(py, "sort_keys"), true)?;
        py.import(intern!(py, "json"))?
            .call_method(intern!(py, "dumps"), (value,), Some(&kwargs))?
            .extract()
    }

    /// Loop while allowing Ctrl-C signal checks.
    #[pyfunction]
    fn spin(py: Python<'_>, rounds: u64) -> PyResult<u64> {
        let mut total = 0_u64;
        for round in 0..rounds {
            if round % 1024 == 0 {
                py.check_signals()?;
            }
            total = total.wrapping_add(round);
        }
        Ok(total)
    }

    /// Domain error.
    enum ModelError {
        Unknown(String),
        Empty,
    }

    impl From<ModelError> for PyErr {
        fn from(error: ModelError) -> Self {
            match error {
                ModelError::Unknown(name) => PyKeyError::new_err(name),
                ModelError::Empty => PyValueError::new_err("model name must not be empty"),
            }
        }
    }

    /// Look up model context size; convert domain errors to Python exceptions.
    #[pyfunction]
    fn context_size(name: &str) -> Result<u32, ModelError> {
        match name {
            "" => Err(ModelError::Empty),
            "small" => Ok(8192),
            other => Err(ModelError::Unknown(other.to_owned())),
        }
    }

    /// Await a Python coroutine from Rust and double its result.
    #[pyfunction]
    fn await_and_double(py: Python<'_>, make_coroutine: Py<PyAny>) -> PyResult<Bound<'_, PyAny>> {
        pyo3_async_runtimes::tokio::future_into_py(py, async move {
            let future = Python::attach(|py| {
                let coroutine = make_coroutine.bind(py).call0()?;
                pyo3_async_runtimes::tokio::into_future(coroutine)
            })?;
            let value = future.await?;
            let number: i64 = Python::attach(|py| value.extract(py))?;
            Ok(number * 2)
        })
    }

    static DROPPED: AtomicBool = AtomicBool::new(false);

    struct DropFlag;

    impl Drop for DropFlag {
        fn drop(&mut self) {
            DROPPED.store(true, Ordering::SeqCst);
        }
    }

    /// Sleep for one minute unless the Python task cancels.
    #[pyfunction]
    fn sleep_long(py: Python<'_>) -> PyResult<Bound<'_, PyAny>> {
        pyo3_async_runtimes::tokio::future_into_py(py, async move {
            let _flag = DropFlag;
            tokio::time::sleep(Duration::from_secs(60)).await;
            Ok(())
        })
    }

    /// Report whether the future behind `sleep_long` dropped.
    #[pyfunction]
    fn was_dropped() -> bool {
        DROPPED.load(Ordering::SeqCst)
    }
}
```

## tests/test_patterns.py

```python
import asyncio
import gc
import weakref

import pytest

import pyo3_patterns as m


def test_signatures() -> None:
    assert m.complete("hi") == "hi|0.7|0|0"
    assert m.complete("hi", temperature=0.1, stop=["a", "b"], seed=1) == "hi|0.1|2|1"
    with pytest.raises(TypeError):
        m.complete(prompt="hi")
    with pytest.raises(TypeError):
        m.complete("hi", 0.1)
    assert m.join("a", "b") == "a b"


def test_conversions() -> None:
    assert m.part_count("one") == 1
    assert m.part_count(["a", "b"]) == 2
    with pytest.raises(TypeError):
        m.part_count(3)
    assert m.describe({"model": "small"}) == "small:0"
    assert m.describe({"model": "small", "max_tokens": 9}) == "small:9"
    with pytest.raises(KeyError):
        m.describe({})
    assert m.usage() == {"input_tokens": 3, "output_tokens": 5}
    assert m.headers() == {"accept": "json"}
    assert m.checksum(b"\x01\x02") == 3
    with pytest.raises(TypeError):
        m.checksum(bytearray(b"\x01"))
    assert m.first([4, 5]) == 4
    assert m.first([]) is None
    assert m.first((4, 5)) == 4
    with pytest.raises(TypeError, match="Can't extract `str` to `Vec`"):
        m.first("45")
    assert (m.kind([]), m.kind({}), m.kind(1)) == ("list", "dict", "other")


def test_enums() -> None:
    assert m.Role.User == m.Role.User
    assert m.Role.User != m.Role.Assistant
    assert m.Role.Assistant == 1
    assert len({m.Role.User, m.Role.User}) == 1
    token, done = m.events()
    assert isinstance(token, m.Event.Token)
    assert isinstance(token, m.Event)
    assert token.text == "hi"
    match done:
        case m.Event.Done(reason=reason):
            assert reason == "stop"
        case _:
            raise AssertionError


def test_class_options() -> None:
    a = m.Message("hi")
    assert (a.role, a.text) == ("user", "hi")
    assert str(a) == "user: hi"
    assert repr(a) == 'Message("hi", role="user")'
    assert len(a) == 2
    assert a == m.Message("hi")
    assert hash(a) == hash(m.Message("hi"))
    assert m.Message("a") < m.Message("b")
    assert m.Message.MAX_LEN == 4096
    assert m.Message.system("s").role == "system"
    assert m.Message.from_pair(("tool", "t")).role == "tool"
    with pytest.raises(AttributeError):
        a.text = "x"
    assert m.shout(a) == "HI"
    assert m.into_text(a) == "hi"


def test_mutable_class() -> None:
    c = m.Counter()
    c.value = 4
    assert c.bump() == 5
    assert c.value == 5


def test_gc_cycle_is_collected() -> None:
    class Node:
        pass

    node = Node()
    node.holder = m.Holder(node)
    ref = weakref.ref(node)
    del node
    gc.collect()
    assert ref() is None


def test_call_python_and_signals() -> None:
    assert m.dumps({"b": 1, "a": 2}) == '{"a": 2, "b": 1}'
    assert m.spin(5000) == sum(range(5000))


def test_error_conversion() -> None:
    assert m.context_size("small") == 8192
    with pytest.raises(KeyError, match="big"):
        m.context_size("big")
    with pytest.raises(ValueError, match="must not be empty"):
        m.context_size("")


def test_await_python_and_cancel() -> None:
    async def seven() -> int:
        await asyncio.sleep(0.01)
        return 7

    async def main() -> int:
        result = await m.await_and_double(seven)
        task = asyncio.ensure_future(m.sleep_long())
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0.1)
        return result

    assert asyncio.run(main()) == 14
    assert m.was_dropped()
```
