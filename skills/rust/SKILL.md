---
name: rust
description: Modern Rust coding conventions targeting Rust 1.100 and Edition 2024. Covers Edition 2024 baseline replacements, ownership and borrowing, error handling with thiserror and anyhow, idiomatic API design, and common Rust anti-patterns. Use when writing, reviewing, or refactoring Rust code.
---

# Rust

Apply these conventions when writing, reviewing, or refactoring Rust code on the Rust 1.100 and Edition 2024 baseline.

## Modern Rust baseline

| Use | Instead of | Since |
|---|---|---|
| `edition = "2024"` in `Cargo.toml` | `edition = "2021"` | 1.85 |
| `#[expect(lint, reason = "...")]` | `#[allow(lint)]`; warns when lint stops firing | 1.81 |
| `std::sync::LazyLock` and `OnceLock` | `lazy_static!` and `once_cell` | 1.80 / 1.70 |
| Native `async fn` in traits | `#[async_trait]`, needed only for `dyn Trait` | 1.75 |
| Async closures: `async \|\| { ... }` | Closures returning `async` blocks | 1.85 |
| Let chains: `if let Some(x) = a && x > 0` | Nested `if let` | 1.88, Edition 2024 |
| `let Some(x) = opt else { return; };` | `match` with early return | 1.65 |
| `std::hint::black_box` | Deprecated `criterion::black_box` | 1.66 |
| `std::hint::cold_path()` | Nightly `std::intrinsics::{likely, unlikely}` | 1.95 |
| Never type `!` in type positions | `std::convert::Infallible`, aliased to `!` | 1.100 |
| `Vec::new_in` and `Box::new_in` with `std::alloc::Allocator` | Nightly `allocator_api` | 1.100 |
| `thiserror = "2"` | `thiserror = "1"` | Crate |

## Core rules

- **Borrow before cloning:** accept `&T`, `&str`, `&[T]`, and `&Path` instead of `&String`, `&Vec<T>`, or `.clone()`, and use `Cow<'a, T>` for conditional ownership.
- **Propagate recoverable errors:** use `thiserror` in libraries and `anyhow` in applications, attach context lazily with `.with_context`, write lowercase error messages with no trailing punctuation, and avoid `.unwrap()` in production code.
- **Parse at boundaries:** validate untrusted inputs into newtypes at entry points and represent mutually exclusive states with enums.
- **Design ergonomic traits and APIs:** accept `impl AsRef<T>` for borrowed inputs and `impl Into<T>` when taking ownership, implement `From` instead of `Into`, derive `Debug`, `Clone`, and `PartialEq` eagerly, and mark public extensible types `#[non_exhaustive]` and builders `#[must_use]`.
- **Keep abstractions concrete:** prefer `impl Trait` or enums over `Box<dyn Trait>`, and wait for real polymorphism before extracting traits.

## References

Read the reference file matching the task.

| Topic | File |
|---|---|
| Borrowing, lifetimes, `Cow`, `Rc` vs `Arc`, interior mutability, locks, `Copy`, `Clone`, and `Box` sizing | [references/ownership-and-borrowing.md](references/ownership-and-borrowing.md) |
| `thiserror`, `anyhow`, builders, conversions, derives, extension traits, optional `serde`, and boundary newtypes | [references/errors-and-api.md](references/errors-and-api.md) |
| Core anti-patterns for panics, ignored errors, cloning, owned-container references, stringly-typed APIs, and over-abstraction | [references/anti-patterns.md](references/anti-patterns.md) |
