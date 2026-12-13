# Rust errors, API design, and types

Design library and application errors, ergonomic public APIs, and compile-time type safety.

## Error handling

- Use `thiserror` with `#[derive(thiserror::Error, Debug)]` for library errors and `anyhow` with `anyhow::Result`, `bail!`, and `ensure!` for applications.
- Use `#[from]` on `thiserror` variants for automatic `From` conversion and `source()`, `#[source]` when capturing extra context fields alongside `.map_err(...)`, and `#[error(transparent)]` to delegate both `Display` and `source()`. Never write a blanket `impl<E: std::error::Error> From<E>` that blocks specific conversions.
- Prefer lazy `.with_context(|| ...)` over `.context(format!(...))` so hot `Ok` paths avoid formatting and allocating.
- Format `anyhow::Error` with `{:#}` for full cause chains and `{:?}` for debug output with backtraces; walk causes with `err.chain()` and recover typed library errors with `err.downcast_ref::<T>()`.
- Write lowercase error messages with no trailing punctuation—except proper nouns, acronyms such as `JSON` or `HTTP`, and error codes.
- Mark public error enums `#[non_exhaustive]` and document failure conditions in `# Errors` sections.
- Reserve `.expect("BUG: ...")` for internal invariants, startup assertions, and tests. Enable Clippy `unwrap_used`, `expect_used`, and `missing_errors_doc`.

## API design

- **Builders:** Prefer consuming setters taking `mut self -> Self` by default, borrowing setters taking `&mut self -> &mut Self` for reusable builders, and typestate builders when required fields must be checked at compile time. Mark builders and `-> Self` setters `#[must_use]`.
- **Traits and conversions:**
  - Implement `From<T>` rather than `Into<U>` so the blanket `Into` impl works automatically; enable `clippy::from_over_into`.
  - Use `impl AsRef<T>` for cheap read-only borrows, `Borrow<T>` when `Eq` and `Hash` consistency is required for map lookups, and `impl Into<T>` when taking ownership. Avoid `impl Into<T>` on trait objects, recursive struct fields, or return types.
  - Derive `Debug`, `Clone`, and `PartialEq` eagerly on public types. Never derive `Eq` or `Ord` on types holding floats, keep manual `Hash` consistent with `PartialEq`, and write custom `Debug` impls that redact secrets.
  - Implement `Default` only when sensible defaults exist; use manual `impl Default` on stable when struct fields need non-zero defaults.
- **Sealing and extension traits:**
  - Seal public traits with `mod private { pub trait Sealed {} }` and `pub trait MyTrait: private::Sealed` when external implementations would break invariants. Use partial sealing when only core methods must stay sealed.
  - Name extension traits `*Ext`, place method-specific bounds in method `where` clauses rather than on the trait impl, and expose them from a submodule so callers opt in.
- **Future-proofing and `#[must_use]`:**
  - Mark public enums, public structs, and extensible enum variants `#[non_exhaustive]` when future additions are expected; omit it on internal types and closed enums such as `Ordering`.
  - Raise `[lints.rust] unused_must_use = "deny"` and enable Clippy `must_use_candidate`, `return_self_not_must_use`, and `double_must_use`.
- **Optional `serde` in libraries:**
  - Gate `serde` behind an optional dependency unless serialization is the crate's core purpose, and test with default features, `--features serde`, and `--all-features`:

```toml
[dependencies]
serde = { version = "1.0", features = ["derive"], optional = true }

[features]
serde = ["dep:serde"]
```

```rust
#[cfg_attr(feature = "serde", derive(serde::Serialize, serde::Deserialize))]
pub struct Config { /* ... */ }
```

## Type safety

- Parse untrusted input at system boundaries into validated newtypes—such as `UserId(u64)` and `Email(String)`—using `#[serde(transparent)]` or custom `Deserialize` impls that delegate to constructors.
- Model mutually exclusive states with enums or typestate. When moving owned fields out of `&mut self` during state transitions, use `std::mem::replace(&mut self.state, DummyState)` and restore on error.
- Use `std::marker::PhantomData` with the variance the type requires: `PhantomData<T>` for ownership and covariance, `PhantomData<&'a T>` for borrowed lifetimes, `PhantomData<fn(T)>` for contravariance, and `PhantomData<fn(T) -> T>` for invariance.
- Use `!` in type positions—such as `Result<(), !>`—on Rust 1.100+, where `std::convert::Infallible` is an alias of `!`. Use `std::convert::Infallible` when targeting MSRV below 1.100.
- Put trait bounds on `impl` blocks and functions rather than struct definitions unless the struct layout itself requires the bound.
- Mark single-field FFI newtypes `#[repr(transparent)]` so they keep the exact ABI, alignment, and `NonZero*` niche optimization of the inner field alongside `unsafe extern "C"` blocks in Edition 2024.
