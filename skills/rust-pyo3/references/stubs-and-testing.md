# Type stubs and testing

Generate and verify `.pyi` stubs with maturin and test both Rust logic and Python bindings.

## Type stubs

```bash
uv run maturin generate-stubs --out python       # Write python/my_pkg/_native.pyi
uv run maturin build --release --generate-stubs  # Embed .pyi in the wheel
```

- Enable PyO3's `experimental-inspect` feature and use declarative modules for stub generation.
- `generate-stubs` writes files in package layout under `--out`; `--out python` places the stub beside `__init__.py`.
- Doc comments become stub docstrings, `#[new]` becomes `__new__`, and integer parameters map to `SupportsIndex`.
- Annotate `future_into_py` returns and callable parameters in `#[pyo3(signature = ...)]`—such as `#[pyo3(signature = (text, delay_ms) -> "collections.abc.Awaitable[str]")]` and `on_progress: "collections.abc.Callable[[int], object]"`—otherwise they emit `Any`.
- **Add missing imports manually to generated stubs**, such as `import collections.abc`, because maturin omits imports referenced in signature annotations, causing `ty` `unresolved-reference` errors and `stubtest` failures.
- **Fix re-exported exceptions manually:** re-exported exceptions drop `__all__` and emit `def __getattr__(name: str) -> Incomplete: ...`; add the exception class and `__all__` by hand and delete `__getattr__`.
- Generate stubs using the oldest supported Python version.
- Treat generated stubs as drafts and verify them in CI with `uv run ty check` and `uv run --with mypy python -m mypy.stubtest my_pkg._native`; `stubtest` validates stubs against compiled modules without adding `mypy` as a project dependency.

## Testing

- Test pure Rust logic with `cargo test` by isolating business logic from Python types so unit tests need no interpreter.
- Test the built extension with `uv run pytest`, covering exception types and messages, `async for` streams, and threaded callbacks.
- Test free-threaded execution with `python3.14t -X gil=0 -m pytest`.
