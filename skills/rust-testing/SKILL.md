---
name: rust-testing
description: "Write and organize Rust unit, integration, async, property-based, doc, and Criterion benchmark tests in Edition 2024. Covers module layout, #[tokio::test], panic tests, RAII cleanup, Edition 2024 env-var safety, mockall, proptest, doctests, and benchmark baselines. Use when writing, reviewing, or debugging Rust tests or benchmarks."
---

# Rust testing and benchmarking

Structure unit, integration, async, property-based, doc, and benchmark tests cleanly in Edition 2024.

## Unit and integration test layout

- Place unit tests inside `#[cfg(test)] mod tests { use super::*; }` in the module under test so private items stay accessible and release builds omit test code. Nest submodules for larger suites.
- Place integration tests as `.rs` files directly under `tests/` to exercise only the public API. Place shared helpers in `tests/common/mod.rs` and import via `mod common;` so Cargo does not compile helpers as standalone test binaries.
- Name tests descriptively using `function_condition_expected_result` or `scenario_expectation`, and structure bodies with `// Arrange`, `// Act`, and `// Assert` using `matches!` for error variants.
- Run targeted suites with `cargo test --lib`, `cargo test --test '*'`, and `cargo test --test <file> <pattern>`.

## Async tests, panics, and fixtures

- Use `#[tokio::test]` for async tests, `#[tokio::test(flavor = "current_thread")]` for single-threaded isolation, and `#[tokio::test(start_paused = true)]` with `tokio::time::advance(Duration)` for deterministic timers.
- Test expected panics with `#[should_panic(expected = "substring")]` rather than `catch_unwind`; combine with `-> Result<(), Error>` when setup uses `?`. Never use `#[should_panic]` for recoverable errors.
- Clean up test resources with RAII guards such as `tempfile::TempDir`, `tempfile::NamedTempFile`, and `scopeguard::defer!`.
- In Edition 2024, `std::env::set_var` and `std::env::remove_var` are `unsafe` because `cargo test` runs tests across parallel threads. Pass configuration values directly instead; when mutating environment variables is unavoidable, serialize those tests with `serial_test` and restore prior values in a `Drop` guard with a `// SAFETY:` comment.

## Mocking and property-based testing

- Define traits at external dependency boundaries to enable mocking.
- Use `mockall` with `#[cfg_attr(test, mockall::automock)]`, `.expect_<method>()`, `.with(...)`, `.withf(...)`, `.times(...)`, `.returning(...)`, and `mockall::Sequence` for ordered calls.
- Native `async fn` in traits works with `mockall` for static dispatch, though it is not dyn-compatible; place `#[async_trait::async_trait]` below `#[automock]` only when `Box<dyn Trait>` is necessary.
- Use `proptest` and `proptest_derive::Arbitrary` to verify roundtrips, idempotence, commutativity, associativity, and invariants using `any::<T>()`, regex strategies, `prop::collection::vec`, and `prop_assert!`.

## Doctests and benchmarks

- Keep doc examples executable and verify with `cargo test --doc`. Tag non-runnable blocks with `no_run`, `compile_fail`, or `ignore`.
- Configure Criterion benchmarks in `benches/` with `[[bench]] name = "..." harness = false` in `Cargo.toml`, using `std::hint::black_box`, `BenchmarkId`, and `Throughput::Bytes`.
- Compare performance across changes with `cargo bench -- --save-baseline main` and `cargo bench -- --baseline main`.
