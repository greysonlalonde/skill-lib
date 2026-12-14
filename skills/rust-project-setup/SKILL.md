---
name: rust-project-setup
description: Standard Cargo.toml profiles, workspace structure, Clippy lints, rustfmt configuration, naming conventions, and crates.io metadata for Rust Edition 2024 projects. Use when creating a new Rust crate or workspace, configuring Cargo.toml, setting up Clippy lints, or preparing a crate for release.
---

# Rust project setup

Configure Rust crates and workspaces with Edition 2024 profiles, consistent module layout, workspace Clippy lints, and crates.io metadata.

## `Cargo.toml` profiles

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

Do not set `panic = "abort"` in libraries loaded by another runtime, such as PyO3, napi-rs, or C callers, because aborting prevents `catch_unwind` from catching panics and terminates the host process. Set `rust-version` to match the newest standard library APIs used so `clippy::incompatible_msrv` passes under `-D warnings`.

## Project and workspace structure

- Keep `src/main.rs` thin and place library logic in `src/lib.rs` so integration tests and extra binaries in `src/bin/<name>.rs` can import it. Set `default-run` in `[package]` when shipping multiple binaries.
- Keep small crates under 10 files flat in `src/`; group larger crates by feature rather than by type, with a `shared/` module for cross-cutting code.
- Choose one module layout per repository, `foo/mod.rs` or adjacent `foo.rs` and `foo/`, and enforce it with Clippy `mod_module_files` or `self_named_module_files`.
- Restrict internal visibility with `pub(crate)` and `pub(super)`. Flatten public paths in `lib.rs` with `pub use`, and expose a `pub mod prelude` for common traits and core types while avoiding generic names such as `Error` that collide on glob import.
- Use Cargo workspaces with `resolver = "2"`, `[workspace.package]`, `[workspace.dependencies]`, and `[workspace.lints]`. Set `optional = true` in member `Cargo.toml` files rather than in `[workspace.dependencies]`.

## Linting and formatting

Set `edition = "2024"` explicitly in `rustfmt.toml`, because `rustfmt` defaults to Edition 2015 when omitted. Configure lints at workspace level and inherit with `[lints] workspace = true`, assigning `priority = -1` to group-level Clippy lints so individual overrides at priority 0 take precedence:

```toml
[workspace.lints.rust]
let_underscore_drop = "warn"
missing_docs = "warn"
unsafe_code = "deny"
unused_must_use = "deny"

[workspace.lints.rustdoc]
broken_intra_doc_links = "deny"
bare_urls = "warn"

[workspace.lints.clippy]
correctness = { level = "deny", priority = -1 }
suspicious = { level = "warn", priority = -1 }
style = { level = "warn", priority = -1 }
complexity = { level = "warn", priority = -1 }
perf = { level = "warn", priority = -1 }
await_holding_lock = "deny"
await_holding_refcell_ref = "deny"
clone_on_copy = "warn"
clone_on_ref_ptr = "warn"
double_must_use = "warn"
expect_used = "warn"
format_in_format_args = "warn"
from_over_into = "warn"
ignored_unit_patterns = "warn"
missing_errors_doc = "warn"
multiple_unsafe_ops_per_block = "warn"
must_use_candidate = "warn"
ptr_arg = "warn"
redundant_clone = "warn"
return_self_not_must_use = "warn"
undocumented_unsafe_blocks = "deny"
unwrap_used = "warn"
```

Enable `clippy::pedantic` selectively by keeping high-signal lints such as `doc_markdown`, `semicolon_if_nothing_returned`, `needless_pass_by_value`, `redundant_closure_for_method_calls`, and `wildcard_imports`, while omitting noisy lints such as `module_name_repetitions` and `too_many_lines`.

Run verification checks in CI:

```bash
cargo fmt --all --check
cargo clippy --workspace --all-targets -- -D warnings
RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps
```

## Naming and crates.io metadata

- Treat acronyms as words in `UpperCamelCase`, such as `HttpServer`, `TcpStream`, `Uuid`, `Url`, and `Utf8String`, and lowercase in `snake_case`, such as `parse_json`. Prefer `Io` and `Id` over `IO` and `ID`.
- Keep lifetimes short, such as `'a`, `'de`, `'src`, and `'ctx`, and use single uppercase letters for type parameters such as `T`, `E`, `K`, `V`, `S`, and `F`, moving long bounds to `where` clauses.
- Follow standard conversion prefixes: `as_` for `O(1)` borrows `&T -> &U`, `to_` for allocating conversions `&T -> U`, and `into_` for consuming ownership transfer `T -> U`.
- Omit `get_` on simple field getters such as `len()`, `name()`, and `capacity()`, reserving `get` and `get_mut` for fallible or indexed lookups returning `Option`.
- Prefix boolean methods with `is_`, `has_`, `can_`, `should_`, or `needs_`, omitting prefixes on verb methods taking arguments such as `contains` and `starts_with` and on struct fields.
- Implement `iter`, `iter_mut`, and `into_iter` alongside `IntoIterator` for `T`, `&T`, and `&mut T`, naming iterator structs `Iter`, `IterMut`, `IntoIter`, `Keys`, and `Drain` without `*Iterator` suffixes.
- Omit `-rs`, `-rust`, and `rust-` from crate names unless naming a target ecosystem such as `python-ast` or `windows-sys`.
- For published crates, populate `name`, `version`, `license`, `description` of at most 256 characters, `repository`, `documentation`, `readme`, up to five specific `keywords`, and `categories` in `[package]`. Prefer opt-in `std = []` features over negative `no-std` feature names, and verify before release with `cargo package --list` and `cargo publish --dry-run`.
