# Rust naming, project layout, lints, and packaging

Apply idiomatic naming, crate and workspace structure, Clippy configuration, and crates.io packaging rules.

## Naming conventions

- Treat acronyms as words in `UpperCamelCase`—`HttpServer`, `TcpStream`, `Uuid`, `Url`, `Utf8String`—and lowercase in `snake_case`—`parse_json`. Two-letter `Io` and `Id` are preferred over `IO` and `ID`.
- Keep lifetimes short—`'a`, `'de`, `'src`, `'ctx`—and use single uppercase letters for type parameters—`T`, `E`, `K`, `V`, `S`, `F`—moving long bounds to `where` clauses.
- Use conversion prefixes strictly:
  - `as_`: `O(1)` free borrow `&T -> &U`, plus `as_*_mut`
  - `to_`: allocating or computing conversion `&T -> U`
  - `into_`: consuming ownership transfer `T -> U`
- Omit `get_` on simple field getters—`len()`, `name()`, `capacity()`—and reserve `get` / `get_mut` for fallible or indexed lookups returning `Option`.
- Prefix boolean methods with `is_`, `has_`, `can_`, `should_`, or `needs_`, preferring positive names unless the negative is primary such as `is_empty()`. Omit prefixes on verb methods taking arguments such as `contains` and `starts_with`, and on struct fields.
- Implement `iter`, `iter_mut`, and `into_iter` alongside `IntoIterator` for `T`, `&T`, and `&mut T`, naming iterator structs after their creating methods—`Iter`, `IterMut`, `IntoIter`, `Keys`, `Drain`—without `*Iterator` suffixes.
- Omit `-rs`, `-rust`, and `rust-` from crate names unless naming a target ecosystem such as `python-ast` or `windows-sys`.

## Project and workspace structure

- Keep `src/main.rs` thin and put logic in `src/lib.rs` so integration tests and extra binaries in `src/bin/<name>.rs` can import it. Set `default-run` in `[package]` when shipping multiple binaries.
- Keep small crates under 10 files flat in `src/`; group larger crates by feature rather than by type, with a `shared/` module for cross-cutting code.
- Choose one module file style per repository—`foo/mod.rs` or adjacent `foo.rs` + `foo/`—and enforce it with Clippy `mod_module_files` or `self_named_module_files`.
- Restrict internal visibility with `pub(crate)` and `pub(super)`. Flatten public paths in `lib.rs` with `pub use`, and expose a `pub mod prelude` for common traits and core types—avoiding generic names like `Error` that clash on glob import.
- Use Cargo workspaces with `resolver = "2"`, `[workspace.package]`, `[workspace.dependencies]`, and `[workspace.lints]`. Member features add to workspace features; set `optional = true` in member `Cargo.toml` files rather than in `[workspace.dependencies]`.

## Linting and formatting

- Set `edition = "2024"` explicitly in `rustfmt.toml`, because rustfmt defaults to Edition 2015 when omitted. Enforce formatting in CI with `cargo fmt --all --check`.
- Configure lints at workspace level and inherit with `[lints] workspace = true`. Assign `priority = -1` to group-level Clippy lints so individual overrides at priority 0 apply:

```toml
[workspace.lints.rust]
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
undocumented_unsafe_blocks = "deny"
multiple_unsafe_ops_per_block = "warn"
```

- Enable `clippy::pedantic` selectively—keeping high-signal lints such as `doc_markdown`, `semicolon_if_nothing_returned`, `needless_pass_by_value`, `redundant_closure_for_method_calls`, and `wildcard_imports`, while allowing noisy lints such as `module_name_repetitions` and `too_many_lines`.
- Run `cargo clippy --workspace --all-targets -- -D warnings` and `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps` in CI.

## Documentation sections and crate metadata

- Document public items with `///` and crate/module roots with `//!`, placing `# Errors`, `# Panics`, `# Safety`, and `# Examples` in order when applicable.
- On `pub unsafe fn` and `pub unsafe trait`, specify exact pointer, alignment, initialization, aliasing, and `isize::MAX` invariants in `# Safety`, paired with `// SAFETY:` comments inside `unsafe` blocks.
- Disambiguate intra-doc links with `fn@`, `mod@`, `struct@`, `enum@`, `trait@`, `type@`, `const@`, and `macro@` prefixes when namespaces collide.
- For published crates, fill `name`, `version`, `license`, `description` of at most 256 characters, `repository`, `documentation`, `readme`, up to five specific `keywords`, and `categories` in `[package]`. Prefer opt-in `std = []` features over negative `no-std` feature names, and verify before release with `cargo package --list` and `cargo publish --dry-run`.
