# Rust doc comments

Use rustdoc `///` and `//!` comments for Rust items, crates, and modules.

## Format

- Place `///` comments directly above documented items, and place `//!` comments at the top of files for enclosing crates or modules.
- Open with a one-sentence summary for rustdoc listings and search results. Place a blank `///` line after summaries when comments continue.
- Write summaries in third person per Rust convention: "Returns the length.", not "Return the length.".
- Write comments in Markdown and enclose code identifiers in backticks.
- Do not repeat types or parameter names shown in signatures.
- Document public items. Document private items only when names do not convey their purpose.
- Use `//` for maintainer notes excluded from generated docs.

## Item docs

```rust
use std::collections::HashMap;
use std::fmt;

/// Error returned when a setting cannot be read.
#[derive(Debug, PartialEq, Eq)]
pub enum SettingError {
    /// No setting has this key.
    Missing(String),
    /// The setting exists but is not a whole number.
    NotANumber {
        /// Key of the setting.
        key: String,
        /// Text found in place of a number.
        value: String,
    },
}

impl fmt::Display for SettingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Missing(key) => write!(f, "setting {key:?} is missing"),
            Self::NotANumber { key, value } => {
                write!(f, "setting {key:?} is not a number: {value:?}")
            }
        }
    }
}

impl std::error::Error for SettingError {}

/// Settings loaded from `key=value` lines.
///
/// Keys are case-sensitive. A later line replaces an earlier one with the
/// same key.
#[derive(Debug, Default)]
pub struct Settings {
    values: HashMap<String, String>,
}

impl Settings {
    /// Parses settings from text with one `key=value` pair per line.
    ///
    /// The parser skips lines without `=`.
    ///
    /// # Examples
    ///
    /// ```
    /// use docs_example::Settings;
    ///
    /// let settings = Settings::parse("port=8080\nhost=localhost");
    /// assert_eq!(settings.get("host"), Some("localhost"));
    /// ```
    #[must_use]
    pub fn parse(text: &str) -> Self {
        let values = text
            .lines()
            .filter_map(|line| line.split_once('='))
            .map(|(key, value)| (key.trim().to_owned(), value.trim().to_owned()))
            .collect();
        Self { values }
    }

    /// Returns the value for `key`, or `None` if no setting has that key.
    #[must_use]
    pub fn get(&self, key: &str) -> Option<&str> {
        self.values.get(key).map(String::as_str)
    }

    /// Returns the value for `key` as a whole number.
    ///
    /// # Errors
    ///
    /// Returns [`SettingError::Missing`] if no setting has that key, and
    /// [`SettingError::NotANumber`] if its value does not parse.
    ///
    /// # Examples
    ///
    /// ```
    /// use docs_example::{SettingError, Settings};
    ///
    /// let settings = Settings::parse("port=8080");
    /// assert_eq!(settings.number("port")?, 8080);
    /// assert!(settings.number("host").is_err());
    /// # Ok::<(), SettingError>(())
    /// ```
    pub fn number(&self, key: &str) -> Result<u32, SettingError> {
        let value = self
            .get(key)
            .ok_or_else(|| SettingError::Missing(key.to_owned()))?;
        value.parse().map_err(|_| SettingError::NotANumber {
            key: key.to_owned(),
            value: value.to_owned(),
        })
    }

    /// Returns the first setting in `keys` that exists.
    ///
    /// # Panics
    ///
    /// Panics if `keys` is empty.
    #[must_use]
    pub fn first_of(&self, keys: &[&str]) -> Option<&str> {
        assert!(!keys.is_empty(), "keys must not be empty");
        keys.iter().find_map(|key| self.get(key))
    }
}
```

- Document enum variants and public fields.
- State what values represent in struct and enum summaries; do not write "A struct that ...".
- State what `None`, empty results, and defaults mean.

## Crate and module docs

```rust
//! Reads settings from `key=value` text.
//!
//! Start with [`Settings::parse`], then read values with [`Settings::get`]
//! or [`Settings::number`].
//!
//! # Examples
//!
//! ```
//! use docs_example::Settings;
//!
//! let settings = Settings::parse("retries=3");
//! assert_eq!(settings.number("retries"), Ok(3));
//! ```
```

State what crates do, name main entry points, and include one working example in `lib.rs`. State what modules provide in module docs.

## Sections

rustdoc requires no fixed sections. Place these headings in order after descriptions:

| Heading | Use when |
|---|---|
| `# Errors` | Function returns `Result`; map error variants to causes |
| `# Panics` | Function can panic; state the condition |
| `# Safety` | Function is `unsafe`; state caller invariants |
| `# Examples` | Usage sample helps callers of public items |

- Use plural `# Examples` even for one example.
- Omit empty sections; do not write "# Panics: never".
- Do not add `# Arguments` or `# Returns` sections; describe parameters and results in prose.

## Examples

`cargo test` compiles and runs doc-comment code blocks.

- Use `?` instead of `unwrap`, ending blocks with hidden return-type lines such as `# Ok::<(), MyError>(())`.
- Hide distracting setup lines with a leading `# `, which rustdoc compiles without displaying.
- Assert results with `assert_eq!` so examples double as tests.
- Tag non-runnable blocks: use ` ```no_run ` to compile without running, ` ```compile_fail ` to require a compile error, ` ```ignore ` to skip compilation, and ` ```text ` for non-Rust blocks.

## Links

Link items by path in square brackets so rustdoc validates targets.

| Form | Links to |
|---|---|
| ``[`Settings`]`` | Type in scope |
| ``[`Settings::get`]`` | Method |
| ``[`SettingError::Missing`]`` | Enum variant |
| ``[`std::fs::read`]`` | Item by full path |
| ``[parses][Settings::parse]`` | Item with custom link text |

Link first mentions of types in comments; use plain backticks for later mentions.

## Enforcing

```toml
[lints.rust]
missing_docs = "warn"

[lints.rustdoc]
broken_intra_doc_links = "deny"
bare_urls = "warn"

[lints.clippy]
missing_errors_doc = "warn"
missing_panics_doc = "warn"
missing_safety_doc = "deny"
```

```bash
cargo test --doc                                 # Run doc examples
RUSTDOCFLAGS="-D warnings" cargo doc --no-deps   # Fail on doc warnings
```
