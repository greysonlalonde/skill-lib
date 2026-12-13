# Rust anti-patterns

Avoid these recurring Rust mistakes across error handling, borrowing, and abstractions.

## Panics on recoverable errors

Return `Result` or `Option` for expected failures such as missing files, network errors, database misses, and invalid input. Never use `panic!` for control flow. Reserve `.expect()` for programming bugs and compile-time invariants, such as static regexes inside `std::sync::LazyLock`, poisoned mutexes, or embedded assets, with a message stating the invariant.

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

## Silently ignoring errors

Do not discard `Result` values with bare `let _ = ...`, empty `if let Err(_) = ...`, empty `Err(_) => {}` arms, or `.ok()` when failure matters. Propagate errors with `?`, collect failures in batch loops, or log non-critical telemetry errors. When ignoring an error is intentional, such as closing a socket, add a `// INTENTIONAL:` comment explaining why.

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

## Cloning when borrowing works

Borrow with `&T` for reading, iterating, comparisons, and getters. Use `Cow<'a, str>` for conditional ownership and `Arc<T>` for shared ownership across threads. Clone only when ownership is needed, such as moving into spawned tasks or storing inside a struct.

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

## Owned-container references in parameters

Accept `&str`, `&[T]`, `&mut [T]`, `&Path`, `&OsStr`, and `&T` instead of `&String`, `&Vec<T>`, `&mut Vec<T>`, `&PathBuf`, `&OsString`, and `&Box<T>`. Deref coercion converts owned containers automatically without forcing callers to allocate. Use `impl AsRef<T>` for generic borrowed inputs, or accept owned `String` or `impl Into<String>` when storing. Reserve `&String` and `&mut Vec<T>` for operations requiring `.capacity()` or `.push()`.

```rust
// Bad: forces callers to own a String or Vec
fn greet(name: &String) { /* ... */ }
fn sum(numbers: &Vec<i32>) -> i32 { numbers.iter().sum() }

// Good: accepts literals, slices, arrays, and owned containers
fn greet(name: &str) { /* ... */ }
fn sum(numbers: &[i32]) -> i32 { numbers.iter().sum() }
```

## Stringly-typed APIs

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

## `Box<dyn Trait>` where `impl Trait` or enums work

`Box<dyn Trait>` adds heap allocation and dynamic dispatch. Use `impl Trait` when returning a single concrete type, such as iterators, closures, or futures, and use closed enums when variants are known at compile time. Reserve `Box<dyn Trait>` for open heterogeneous collections, runtime-selected backends, or recursive types.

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

## Over-abstracting with speculative generics

Avoid single-implementation traits, deep `where T: A + B + C + D` bounds, unused type parameters, and marker-trait hierarchies. Use concrete types in private code and wait for real polymorphism, typically three concrete implementations, before extracting a trait.
