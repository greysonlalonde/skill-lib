---
name: rust
description: Modern Rust coding conventions targeting Rust 1.100 and Edition 2024. Covers Edition 2024 baseline replacements, ownership and memory optimization, error handling with thiserror and anyhow, API and type design, Tokio async safety, performance patterns, Clippy lints, and Cargo.toml release profiles. Use when writing, reviewing, or refactoring Rust code.
---

# Rust

Apply these guidelines when writing, reviewing, or refactoring Rust code on the Rust 1.100 and Edition 2024 baseline.

## Modern Rust baseline

| Use | Instead of | Since |
|---|---|---|
| `edition = "2024"` in `Cargo.toml` | `edition = "2021"` | 1.85 |
| `#[expect(lint, reason = "...")]` | `#[allow(lint)]`; warns when the lint stops firing | 1.81 |
| `std::sync::LazyLock` and `OnceLock` | `lazy_static!` and `once_cell` | 1.80 / 1.70 |
| Native `async fn` in traits | `#[async_trait]`, needed only for `dyn Trait` | 1.75 |
| Async closures: `async \|\| { ... }` | Closures returning `async` blocks | 1.85 |
| Let chains: `if let Some(x) = a && x > 0` | Nested `if let` | 1.88, Edition 2024 |
| `let Some(x) = opt else { return; };` | `match` with early return | 1.65 |
| `std::hint::black_box` | Deprecated `criterion::black_box` | 1.66 |
| `std::hint::cold_path()` | Nightly `std::intrinsics::{likely, unlikely}` | 1.95 |
| Never type `!` in type positions | `std::convert::Infallible`, aliased to `!` | 1.100 |
| `Vec::new_in` and `Box::new_in` with `std::alloc::Allocator` | Nightly `allocator_api` | 1.100 |
| `thiserror = "2"` | `thiserror = "1"` | — |

## Core rules

**Ownership and memory**

- Borrow with `&T`, `&str`, and `&[T]` instead of `.clone()`, `&String`, or `&Vec<T>`; use `Cow<'a, T>` for conditional ownership.
- Pre-allocate with `with_capacity`, reuse buffers with `clear` and `extend` or `clone_from`, and avoid `format!` on hot paths.
- Box large enum variants, use `Box<[T]>` for fixed-size slices, and assert hot struct sizes in tests.

**Error handling**

- Use `thiserror` in libraries and `anyhow` in applications; attach context with `.context` or `.with_context`.
- Do not call `.unwrap()` in production code; reserve `.expect()` for documented invariants and propagate errors with `?`.
- Write lowercase error messages with no trailing punctuation.

**API and type design**

- Parse untrusted input into validated newtypes at boundaries and model mutually exclusive states with enums or typestate.
- Accept `impl AsRef<T>` for borrowed inputs and `impl Into<T>` when taking ownership.
- Implement `From`, not `Into`; derive `Debug`, `Clone`, and `PartialEq` eagerly; gate `serde` derives behind a feature flag.
- Mark public enums and structs `#[non_exhaustive]` when future variants or fields are expected, and add `#[must_use]` to builders and pure results.

**Async**

- Never hold `std::sync::Mutex` or `RwLock` guards across `.await` points; release locks or clone data first.
- Offload blocking I/O and CPU-bound work with `tokio::fs` or `tokio::task::spawn_blocking`.
- Use bounded channels for backpressure, `JoinSet` for dynamic task groups, and `CancellationToken` for graceful shutdown.

**Performance and linting**

- Profile before optimizing; prefer lazy iterator chains without intermediate `.collect()` calls.
- Configure workspace lints in `Cargo.toml`: deny `clippy::correctness` and `clippy::undocumented_unsafe_blocks`, warn on `clippy::suspicious`, `clippy::style`, `clippy::complexity`, `clippy::perf`, and `missing_docs`, and enable `clippy::pedantic` selectively.

## Cargo.toml profile

```toml
[package]
edition = "2024"
rust-version = "1.85"  # Lowest supported Rust version

[profile.release]
opt-level = 3
lto = "fat"
codegen-units = 1
panic = "abort"
strip = true

[profile.bench]
inherits = "release"
debug = true
strip = false

[profile.dev]
opt-level = 0
debug = true

[profile.dev.package."*"]
opt-level = 3  # Optimize dependencies in dev builds
```

Do not set `panic = "abort"` in libraries loaded by another runtime, such as PyO3, napi-rs, or C callers; aborting prevents `catch_unwind` from catching panics and terminates the host process.

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| Ownership, borrowing, interior mutability, layout, and memory | [references/ownership-and-memory.md](references/ownership-and-memory.md) |
| Error handling, API design, builders, traits, and type safety | [references/errors-and-api.md](references/errors-and-api.md) |
| Async Tokio patterns, channels, streams, and async traits | [references/async.md](references/async.md) |
| Profiling, iteration, SIMD, cache layout, and build tuning | [references/performance.md](references/performance.md) |
| Unit, integration, async, property, and benchmark tests | [references/testing.md](references/testing.md) |
| Naming, project layout, workspaces, Clippy lints, and packaging | [references/project-and-lints.md](references/project-and-lints.md) |
| Common Rust anti-patterns and detection lints | [references/anti-patterns.md](references/anti-patterns.md) |
