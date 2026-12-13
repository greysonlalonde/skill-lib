# Errors and API design

Design library and application errors, ergonomic public APIs, and boundary domain types.

## Error handling

- Use `thiserror` with `#[derive(thiserror::Error, Debug)]` for library errors and `anyhow` with `anyhow::Result`, `bail!`, and `ensure!` for applications.
- Use `#[from]` on `thiserror` variants for automatic `From` conversion and `source()`, `#[source]` when capturing extra context fields alongside `.map_err(...)`, and `#[error(transparent)]` to delegate both `Display` and `source()`. Never write a blanket `impl<E: std::error::Error> From<E>` that blocks specific conversions.
- Prefer lazy `.with_context(|| ...)` over `.context(format!(...))` so hot `Ok` paths avoid formatting and allocating.
- Format `anyhow::Error` with `{:#}` for full cause chains and `{:?}` for debug output with backtraces. Walk causes with `err.chain()` and recover typed library errors with `err.downcast_ref::<T>()`.
- Write lowercase error messages with no trailing punctuation, keeping proper nouns, acronyms such as `JSON` or `HTTP`, and error codes capitalized.
- Mark public error enums `#[non_exhaustive]` and document failure conditions in `# Errors` sections.
- Reserve `.expect("BUG: ...")` for internal invariants, startup assertions, and tests.

## API design

- **Builders:** prefer consuming setters taking `mut self -> Self` by default, borrowing setters taking `&mut self -> &mut Self` for reusable builders, and typestate builders when required fields must validate at compile time. Mark builders and `-> Self` setters `#[must_use]`.
- **Traits and conversions:**
  - Implement `From<T>` rather than `Into<U>` so the blanket `Into` impl works automatically.
  - Use `impl AsRef<T>` for cheap read-only borrows, `Borrow<T>` when `Eq` and `Hash` consistency matters for map lookups, and `impl Into<T>` when taking ownership. Avoid `impl Into<T>` on trait objects, recursive struct fields, or return types.
  - Derive `Debug`, `Clone`, and `PartialEq` eagerly on public types. Never derive `Eq` or `Ord` on types holding floats, keep manual `Hash` consistent with `PartialEq`, and write custom `Debug` impls that redact secrets.
  - Implement `Default` only when sensible defaults exist, using manual `impl Default` when struct fields require non-zero defaults.
- **Extension traits:** name extension traits `*Ext`, place method-specific bounds in method `where` clauses rather than on the trait impl, and expose them from a submodule so callers opt in.
- **Future-proofing and `#[must_use]`:** mark public enums, public structs, and extensible enum variants `#[non_exhaustive]` when future additions are expected, omitting it on internal types and closed enums such as `Ordering`.
- **Optional `serde` in libraries:** gate `serde` behind an optional dependency unless serialization is the crate's core purpose, and test with default features, `--features serde`, and `--all-features`:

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

## Boundary types and state

- Parse untrusted input at system boundaries into validated newtypes, such as `UserId(u64)` and `Email(String)`, using `#[serde(transparent)]` or custom `Deserialize` impls that delegate to constructors.
- Model mutually exclusive states with enums. When moving owned fields out of `&mut self` during state transitions, use `std::mem::replace(&mut self.state, DummyState)` and restore on error.
- Place trait bounds on `impl` blocks and functions rather than struct definitions unless struct layout requires the bound.
