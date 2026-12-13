# Rust anti-patterns

Avoid these common Rust mistakes across error handling, ownership, async code, iteration, and type design.

## Error handling and panics

### Avoid `.unwrap()`, lazy `.expect()`, and panicking on recoverable errors

Return `Result` or `Option` for expected failures such as missing files, network errors, database misses, and invalid input. Never use `panic!` for control flow. Reserve `.expect()` for programming bugs and compile-time invariants—such as static regexes inside `std::sync::LazyLock`, poisoned mutexes, or embedded assets—with a message stating the invariant.

```rust
// Bad: crashes on expected failures
let content = std::fs::read_to_string("config.toml").unwrap();
let age: u32 = input.parse().expect("invalid age");
if age < 18 {
    panic!("age must be at least 18");
}

// Good: propagate recoverable errors and reserve expect for invariants
static DIGITS: std::sync::LazyLock<Regex> = std::sync::LazyLock::new(|| {
    Regex::new(r"^\d+$").expect("static regex is valid")
});

fn load_config(path: &Path) -> anyhow::Result<Config> {
    let content = std::fs::read_to_string(path).context("failed to read config")?;
    toml::from_str(&content).context("failed to parse config")
}
```

### Do not silently ignore errors

Do not discard `Result` values with bare `let _ = ...`, empty `if let Err(_) = ...`, empty `Err(_) => {}` arms, or `.ok()` when failure matters. Propagate errors with `?`, collect failures in batch loops, or log non-critical telemetry errors. When ignoring an error is intentional—such as closing a socket—add a `// INTENTIONAL:` comment explaining why.

```rust
// Bad: failures vanish silently
let _ = write_to_file(data);
if let Err(_) = send_notification() {}

// Good: propagate, log, or document intentional ignores
send_notification()?;
if let Err(err) = metrics_client.record(name, value) {
    tracing::debug!("failed to record metric {name}: {err}");
}
// INTENTIONAL: socket shutdown errors are not actionable
let _ = stream.shutdown(Shutdown::Both);
```

## Ownership, borrowing, and parameters

### Do not clone when borrowing works

Borrow with `&T` for reading, iterating, comparisons, and getters. Use `Cow<'a, str>` for conditional ownership and `Arc<T>` for shared ownership across threads. Clone only when ownership is required, such as moving into `tokio::spawn` or storing inside a struct.

```rust
// Bad: clones for read-only work
for item in items.clone() {
    process(&item);
}
fn name(&self) -> String {
    self.name.clone()
}

// Good: borrow for reads and use Cow when mutation is conditional
for item in &items {
    process(item);
}
fn name(&self) -> &str {
    &self.name
}
```

### Accept slices and borrowed views instead of owned-container references

Accept `&str`, `&[T]`, `&mut [T]`, `&Path`, `&OsStr`, and `&T` instead of `&String`, `&Vec<T>`, `&mut Vec<T>`, `&PathBuf`, `&OsString`, and `&Box<T>`. Deref coercion converts owned containers automatically without forcing callers to allocate. Use `impl AsRef<T>` for generic borrowed inputs, or accept owned `String` / `impl Into<String>` when storing. Reserve `&String` and `&mut Vec<T>` for operations that require `.capacity()` or `.push()`.

```rust
// Bad: forces callers to own a String or Vec
fn greet(name: &String) { /* ... */ }
fn sum(numbers: &Vec<i32>) -> i32 { numbers.iter().sum() }

// Good: accepts literals, slices, arrays, and owned containers
fn greet(name: &str) { /* ... */ }
fn sum(numbers: &[i32]) -> i32 { numbers.iter().sum() }
```

## Async concurrency

### Never hold locks across `.await` points

Holding a `std::sync::Mutex` or `std::sync::RwLock` guard across `.await` can deadlock the runtime. Holding a `tokio::sync::Mutex` or `RwLock` guard across slow I/O stalls other tasks. Extract or clone needed data inside a short scope and drop the guard before `.await`, or isolate shared state behind an `mpsc` and `oneshot` task.

```rust
// Bad: std::sync::Mutex held across await
async fn update(data: &std::sync::Mutex<Vec<i32>>) {
    let mut guard = data.lock().expect("mutex poisoned");
    let next = fetch_next().await;
    guard.push(next);
}

// Good: drop guard before await
async fn update(data: &std::sync::Mutex<Vec<i32>>) {
    let last = {
        let guard = data.lock().expect("mutex poisoned");
        guard.last().copied()
    };
    let next = fetch_next(last).await;
    data.lock().expect("mutex poisoned").push(next);
}
```

## Iteration, allocations, and performance

### Prefer iterators over manual indexing

Avoid `for i in 0..len { data[i] }`, which bounds-checks accesses, risks off-by-one bugs, and inhibits auto-vectorization. Use `for x in &data`, `.iter_mut()`, `.zip()`, `.enumerate()`, `.first()`, and `.last()`. Reserve manual indexing for non-sequential or multi-dimensional access.

```rust
// Bad: manual bounds-checked indexing
fn dot_product(a: &[f64], b: &[f64]) -> f64 {
    let mut sum = 0.0;
    for i in 0..a.len().min(b.len()) {
        sum += a[i] * b[i];
    }
    sum
}

// Good: safe, vectorizable iterator chain
fn dot_product(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(&x, &y)| x * y).sum()
}
```

### Do not collect intermediate iterators

Calling `.collect()` mid-chain adds heap allocations and prevents iterator fusion. Keep chains lazy and collect once at the end, or return `impl Iterator<Item = ...>` so callers decide whether to allocate. Use `.any()`, `.all()`, `.count()`, `.sum()`, `.find()`, `.next()`, and `.last()` instead of collecting to inspect results. Collect only when sorting, indexing randomly, or iterating multiple times.

```rust
// Bad: allocates intermediate Vecs
let valid: Vec<_> = items.iter().filter(|i| i.is_valid()).collect();
let has_any = !valid.is_empty();

// Good: short-circuits with zero allocation
let has_any = items.iter().any(Item::is_valid);
```

### Avoid `format!` on hot paths

`format!` allocates a new `String` on each call. In loops and hot paths, reuse a pre-allocated buffer with `clear()` and `write!` or `push_str()`, or implement `Display` so callers control allocation. Reserve `format!` for cold paths such as startup and error messages.

```rust
use std::fmt::Write;

// Bad: allocates a new String on every iteration
for event in events {
    let line = format!("[{}] {}", event.level, event.message);
    logger.log(&line);
}

// Good: reuses one pre-allocated buffer
let mut buf = String::with_capacity(256);
for event in events {
    buf.clear();
    let _ = write!(buf, "[{}] {}", event.level, event.message); // INTENTIONAL: writing to String is infallible
    logger.log(&buf);
}
```

### Do not optimize before profiling

Avoid adding `unsafe` indexing, custom data structures, `#[inline(always)]`, object pools, or manual SIMD without measurement. Write clear, idiomatic Rust first, profile release builds with `cargo flamegraph`, `perf`, or `cargo bench`, optimize measured bottlenecks one change at a time, and document benchmark evidence on non-obvious optimizations.

## Types and abstractions

### Avoid stringly-typed APIs

Replace magic strings and raw primitive IDs with enums and validated newtypes. Parse strings at system boundaries via `FromStr`, `Display`, or `#[serde(rename_all = "snake_case")]` so internal code relies on exhaustive compile-time checks.

```rust
// Bad: accepts typos and swapped arguments
fn process_order(status: &str, priority: &str) { /* ... */ }

// Good: compiler enforces valid states and argument order
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum OrderStatus { Pending, Processing, Completed, Cancelled }

struct UserId(u64);
struct Email(String);
```

### Avoid `Box<dyn Trait>` when `impl Trait` or enums work

`Box<dyn Trait>` adds heap allocation and dynamic dispatch. Use `impl Trait` when returning a single concrete type—such as iterators, closures, or futures—and use closed enums when variants are known at compile time. Reserve `Box<dyn Trait>` for open heterogeneous collections, runtime-selected backends, or recursive types.

```rust
// Bad: unnecessary heap allocation and vtable dispatch
fn evens() -> Box<dyn Iterator<Item = i32>> {
    Box::new((0..10).map(|x| x * 2))
}

// Good: zero-cost static dispatch
fn evens() -> impl Iterator<Item = i32> {
    (0..10).map(|x| x * 2)
}
```

### Do not over-abstract with speculative generics

Avoid single-implementation traits, deep `where T: A + B + C + D` bounds, unused type parameters, and marker-trait hierarchies. Use concrete types in private code and wait for real polymorphism—typically three concrete implementations—before extracting a trait.

## Detection lints

```toml
[lints.rust]
let_underscore_drop = "warn"

[lints.clippy]
await_holding_lock = "deny"
await_holding_refcell_ref = "deny"
clone_on_copy = "warn"
clone_on_ref_ptr = "warn"
expect_used = "warn"
format_in_format_args = "warn"
ignored_unit_patterns = "warn"
ptr_arg = "warn"
redundant_clone = "warn"
unwrap_used = "warn"
```
