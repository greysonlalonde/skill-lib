# Project setup and modules

Configure a PyO3 0.30 and maturin 1.16 repository with `uv`, run fast local rebuilds, and declare extension modules.

## Project layout

```text
Cargo.toml
pyproject.toml
src/lib.rs                  # Rust module "_native"
python/my_pkg/__init__.py   # Python wrapper re-exporting _native
python/my_pkg/py.typed
```

```toml
# Cargo.toml
[package]
name = "my-pkg"
version = "0.1.0"
edition = "2024"
rust-version = "1.85"

[lib]
name = "_native"
crate-type = ["cdylib"]

[dependencies]
pyo3 = { version = "0.30", features = ["abi3", "abi3t", "abi3-py311", "experimental-inspect"] }
pyo3-async-runtimes = { version = "0.30", features = ["tokio-runtime"] }
tokio = { version = "1", features = ["time", "sync"] }
```

```toml
# pyproject.toml
[build-system]
requires = ["maturin>=1.16,<2.0"]
build-backend = "maturin"

[project]
name = "my-pkg"
requires-python = ">=3.11"

[tool.maturin]
python-source = "python"
module-name = "my_pkg._native"

[tool.uv]
# Rebuild the extension on `uv sync` when Rust sources change
cache-keys = [
  { file = "pyproject.toml" },
  { file = "Cargo.toml" },
  { file = "Cargo.lock" },
  { file = "src/**/*.rs" },
]
```

- Keep the native module private as `_native` and re-export public symbols from `__init__.py` so pure-Python helpers and typed wrappers have a clear home.
- Match `lib.name`, the final segment of `module-name`, and the `#[pymodule]` identifier; mismatches raise `ImportError: dynamic module does not define module export function`.
- Set `rust-version` so Cargo reports a clear error on older toolchains.
- Do not add the `extension-module` Cargo feature; maturin 1.9.4+ sets `PYO3_BUILD_EXTENSION_MODULE` during builds, and enabling the feature breaks `cargo test` linking.
- When scaffolding with `uv init --lib --build-backend maturin`, replace the generated PyO3 0.28 / `extension-module` / `abi3-py39` dependency line with the one above.

## Dev loop

- Build and install with `uv sync`. **Without `cache-keys`, uv rebuilds only when `pyproject.toml` changes and ignores Rust edits.** Because `cache-keys` replaces uv's defaults, keep `pyproject.toml` in the list.
- Force rebuilds with `uv sync --reinstall-package my-pkg`, or run `uv run maturin develop --uv` for faster iteration.
- Run `maturin develop` through `uv run` so an inherited `VIRTUAL_ENV` from another project does not receive the build; without `VIRTUAL_ENV` or `CONDA_PREFIX`, maturin targets the nearest `.venv`.
- **Delete stale `.so` files in `python/my_pkg/` when switching interpreters or ABIs.** Python tries `abi3` files before `abi3t`, so a stale `.abi3.so` shadows a fresh `abi3t` build and breaks imports on free-threaded 3.14.

## Modules

- Use the declarative `#[pymodule] mod` syntax, which stub generation requires.
- Place `#[pyfunction]` and `#[pyclass]` items inside the module for automatic export and correct `__module__` attributes.
- Export constants with `#[pymodule_export] const NAME: T = ...;`.
- **Define exceptions with `create_exception!` outside the module and re-export them with `#[pymodule_export] use super::AgentError;`** because exceptions are not exported automatically.
- Write doc comments as Python docstrings.
- Run initialization in a `#[pymodule_init]` function taking no arguments or only `py: Python<'_>` when not adding module attributes; taking the module parameter produces incomplete stubs.
- See [example-project.md](example-project.md) for a complete runnable `src/lib.rs`, `Cargo.toml`, and `pyproject.toml`.
