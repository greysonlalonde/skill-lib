# Classes

Configure PyO3 class options, methods, garbage collection, enums, inheritance, operators, containers, and critical sections.

## Options and methods

- Make `#[pyclass]` types `Send + Sync` so Python can share instances across threads.
- Prefer `#[pyclass(frozen)]` for `&self`-only methods, zero runtime borrow checks, and free-threading safety; store mutable state behind `Mutex` or atomics, and read frozen instances from any thread without a `Python` token via `Py::get()`.
- Non-frozen classes enforce runtime borrow checks; concurrent `&mut self` access raises `RuntimeError: Already borrowed`.
- When calling into Python while holding a `std::sync::Mutex`, lock with `lock_py_attached(py)` from `pyo3::sync::MutexExt` to avoid interpreter deadlocks.
- Define constructors with `#[new]`.
- Do not declare lifetime or generic parameters on `#[pyclass]` types.
- Use class options instead of hand-written boilerplate:

| Option | Effect |
|---|---|
| `get_all`, `set_all` | Generate getters or setters for fields |
| `eq` | Implement `__eq__` from `PartialEq` |
| `ord` | Implement ordering from `PartialOrd`; requires `eq` |
| `hash` | Implement `__hash__` from `Hash`; requires `eq` and `frozen` |
| `str` | Implement `__str__` from `Display`, or from a format string such as `str = "{role}: {text}"` |
| `from_py_object` | Allow passing the class by value; requires `Clone` |
| `subclass` | Allow Python subclassing |

- Configure individual fields with `#[pyo3(get)]` or `#[pyo3(get, set)]`.
- In `#[pymethods]`, use `#[staticmethod]`, `#[classmethod]` with `cls: &Bound<'_, PyType>`, and `#[classattr]` on constants.
- Accept class arguments as `&T` to read Rust fields, `Py<T>` to store handles, or `&Bound<'_, T>` to invoke Python methods.
- **Implement `__traverse__` and `__clear__` on classes storing `Py<...>`** so Python garbage collection breaks reference cycles:

```rust
/// Python object holder participating in garbage collection.
#[pyclass]
struct Holder {
    callback: Option<Py<PyAny>>,
}

#[pymethods]
impl Holder {
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        visit.call(&self.callback)
    }

    fn __clear__(&mut self) {
        self.callback = None;
    }
}
```

Call only `visit.call` inside `__traverse__`; `Python::attach` panics inside it.

## Enums

```rust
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
```

- Unit-variant enums expose one attribute per variant, such as `Role.User`; `eq_int` enables integer equality such as `Role.Assistant == 1`.
- Field-bearing enums expose a base class with per-variant subclasses that support attribute access and structural pattern matching such as `case Event.Done(reason=reason):`.
- Do not mix unit variants into field-bearing enums; write empty struct variants such as `Nothing {}`.
- Subclassing built-in types such as `PyException` with `#[pyclass(extends = ...)]` under `abi3` requires Python 3.12+.

## Inheritance

```rust
/// Base model supporting Python and Rust subclasses.
#[pyclass(subclass, frozen)]
struct Model {
    name: String,
}

#[pymethods]
impl Model {
    #[new]
    fn new(name: String) -> Self {
        Self { name }
    }

    /// Describe the model.
    fn describe(&self) -> String {
        format!("model {}", self.name)
    }
}

/// Chat model extending `Model`.
#[pyclass(extends = Model, frozen)]
struct ChatModel {
    turns: u32,
}

#[pymethods]
impl ChatModel {
    #[new]
    fn new(name: String, turns: u32) -> PyClassInitializer<Self> {
        PyClassInitializer::from(Model { name }).add_subclass(Self { turns })
    }

    /// Read a field from the base class.
    fn summary(self_: PyRef<'_, Self>) -> String {
        format!("{} x{}", self_.as_super().name, self_.turns)
    }
}
```

- Add `subclass` to base classes so Python can subclass them without raising `TypeError`.
- Return `PyClassInitializer<Self>` from subclass `#[new]` constructors; returning `Self` fails to compile.
- Access base fields via `PyRef<'_, Self>` and `as_super()`, chaining `as_super()` for deeper hierarchies.
- In Python subclasses, define a matching `__new__` whenever `__init__` takes different arguments.
- Rust classes can extend Rust classes or built-in types, not Python classes.
- Under `abi3`, extending built-in exceptions requires Python 3.12+, and extending built-in containers such as `PyDict` is unsupported.
- Enums cannot be subclassed.

## Operators

```rust
/// 2D vector with arithmetic operators.
#[pyclass(frozen, eq, from_py_object)]
#[derive(Clone, Copy, PartialEq)]
struct Vec2 {
    x: f64,
    y: f64,
}

#[pymethods]
impl Vec2 {
    fn __add__(&self, other: &Self) -> Self {
        Self { x: self.x + other.x, y: self.y + other.y }
    }

    fn __mul__(&self, factor: f64) -> Self {
        Self { x: self.x * factor, y: self.y * factor }
    }

    fn __rmul__(&self, factor: f64) -> Self {
        self.__mul__(factor)
    }

    fn __neg__(&self) -> Self {
        Self { x: -self.x, y: -self.y }
    }

    fn __abs__(&self) -> f64 {
        self.x.hypot(self.y)
    }

    fn __bool__(&self) -> bool {
        self.x != 0.0 || self.y != 0.0
    }

    fn __call__(&self, factor: f64) -> Self {
        self.__mul__(factor)
    }
}
```

- Special method signatures must match their Python type slot, and `#[pyo3(signature = ...)]` is disallowed except on `__call__`.
- Return `NotImplemented` from arithmetic and comparison methods on mismatched operand types so Python raises `TypeError`.
- Implement reflected operators such as `__rmul__` explicitly for expressions like `2 * v`.
- Return `()` from in-place operators such as `__iadd__`.
- Implementing `__eq__` or `__richcmp__` disables the default `__hash__`; implement `__hash__` explicitly or combine `eq` and `hash` class options.
- Mark classes unhashable with `#[classattr] const __hash__: Option<Py<PyAny>> = None;`.

## Sequences and iterators

```rust
/// Read-only sequence of tokens.
#[pyclass(frozen, sequence)]
struct Tokens {
    items: Vec<String>,
}

#[pymethods]
impl Tokens {
    fn __len__(&self) -> usize {
        self.items.len()
    }

    fn __getitem__(&self, index: isize) -> PyResult<String> {
        let index = if index < 0 {
            self.items.len().checked_add_signed(index)
        } else {
            usize::try_from(index).ok()
        };
        index
            .and_then(|i| self.items.get(i))
            .cloned()
            .ok_or_else(|| PyIndexError::new_err("token index out of range"))
    }

    fn __contains__(&self, item: &str) -> bool {
        self.items.iter().any(|token| token == item)
    }

    fn __iter__(&self) -> TokenIter {
        TokenIter { inner: self.items.clone().into_iter() }
    }
}

/// Iterator over tokens.
#[pyclass]
struct TokenIter {
    inner: std::vec::IntoIter<String>,
}

#[pymethods]
impl TokenIter {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }

    fn __next__(&mut self) -> Option<String> {
        self.inner.next()
    }
}
```

- **Adjust negative indices manually in `__getitem__`**, even with `#[pyclass(sequence)]`, because `tokens[-1]` passes `-1`.
- Raise `IndexError` past the end so Python's fallback iteration and `in` checks stop cleanly.
- Return `Option<T>` from `__next__`, ending iteration on `None`.
- Return a fresh iterator from container `__iter__`, and return `slf` from iterator `__iter__`.
- Mark sequence classes with `#[pyclass(sequence)]` so `len()` populates the sequence slot and libraries such as NumPy recognize them as sequences.

## Mappings

```rust
/// Unhashable mapping from name to score.
#[pyclass(frozen, mapping)]
struct Scores {
    items: Mutex<HashMap<String, i64>>,
}

#[pymethods]
impl Scores {
    #[classattr]
    const __hash__: Option<Py<PyAny>> = None;

    fn __getitem__(&self, key: &str) -> PyResult<i64> {
        let items = self.items.lock().expect("scores lock poisoned");
        items.get(key).copied().ok_or_else(|| PyKeyError::new_err(key.to_owned()))
    }

    fn __setitem__(&self, key: String, value: i64) {
        self.items.lock().expect("scores lock poisoned").insert(key, value);
    }

    fn __delitem__(&self, key: &str) -> PyResult<()> {
        let mut items = self.items.lock().expect("scores lock poisoned");
        items.remove(key).map(|_| ()).ok_or_else(|| PyKeyError::new_err(key.to_owned()))
    }
}
```

- Mark mapping classes with `#[pyclass(mapping)]` so PyO3 leaves sequence slots empty instead of calling `__getitem__` with `0, 1, 2, ...` on `iter(obj)`.
- Calling `iter(obj)` on a `mapping` class without `__iter__` raises `TypeError`.
- Raise `KeyError` on missing keys.

## Critical sections

```rust
use pyo3::sync::critical_section::with_critical_section;

/// Append twice atomically with respect to other threads modifying the list.
#[pyfunction]
fn append_twice(list: &Bound<'_, PyList>, item: &Bound<'_, PyAny>) -> PyResult<()> {
    with_critical_section(list, || {
        list.append(item)?;
        list.append(item)
    })
}
```

- On free-threaded Python, wrap multi-step Python object mutations in `with_critical_section`, or `with_critical_section2` for two objects, to hold per-object locks across the closure.
- Callbacks into the Python interpreter inside a critical section can temporarily release the lock.
- On GIL builds, critical-section helpers are no-ops.
- Guard Rust state with `Mutex` or atomics rather than critical sections.
