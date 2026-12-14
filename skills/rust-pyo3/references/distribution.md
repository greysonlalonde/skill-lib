# Distribution

Package sdists, build ABI and cross-compiled wheels, configure metadata and SBOMs, and publish with `maturin` 1.16.

## Wheels and ABIs

With features `abi3`, `abi3t`, and `abi3-py311`, the build interpreter determines the wheel tag:

| Build interpreter | Wheel | Runs on |
|---|---|---|
| Python 3.11 to 3.14 | `cp311-abi3` | GIL builds 3.11+ |
| Python 3.15+ | `cp315-abi3.abi3t` | GIL and free-threaded 3.15+ |
| Python 3.14t | `cp314-cp314t` | Free-threaded 3.14 only |

Run three builds to cover supported Python versions:

```bash
uv run maturin build --release -i python3.11 -o dist
uv run maturin build --release -i python3.14t -o dist
uv run maturin build --release -i python3.15 -o dist
```

- Require maturin 1.14+ for `abi3t` wheels.
- Generate a cross-platform workflow with `maturin generate-ci github > .github/workflows/CI.yml`, which uses `PyO3/maturin-action@v1` for Linux, musllinux, Windows, and macOS and builds `abi3` and `3.14t` wheels; add a `-i python3.15` build for `abi3t`.
- Configure CI generation in `pyproject.toml` rather than deprecated CLI flags:

```toml
[tool.maturin.generate-ci.github]
pytest = true
trusted-publishing = true
```

## Package contents

- Wheels include the compiled extension and non-ignored files under `python-source`.
- Sdists include `cargo package` files, `pyproject.toml`, and Python sources not excluded by `.gitignore`, whether tracked or untracked.
- **Ignore `__pycache__/`, `*.so`, `*.pyd`, `dist/`, and `target/` in `.gitignore`** so caches and stale builds do not ship.
- Track `Cargo.toml` in git before building sdists in new repositories so `.gitignore` rules apply.
- Inspect artifacts before publishing:

```bash
uv run maturin sdist -o dist && tar -tzf dist/*.tar.gz
unzip -l dist/*.whl
```

- Adjust packaged files with `include` and `exclude`:

```toml
[tool.maturin]
include = [{ path = "LICENSE-THIRD-PARTY", format = "sdist" }]
exclude = ["python/my_pkg/tests/**"]
```

## Source distributions

```bash
uv run maturin sdist -o dist            # Build sdist only without compiling
uv run maturin build --release --sdist  # Build sdist and compile wheels from it
```

- Publish an sdist alongside wheels so platforms without prebuilt wheels can compile from source with a Rust toolchain.
- Run `--sdist` to verify that the sdist builds cleanly.
- Commit `Cargo.lock` so source builds pin the same dependency versions.

## Package metadata

```toml
[project]
name = "my-pkg"
dynamic = ["version"]
requires-python = ">=3.11"
dependencies = ["httpx>=0.28"]

[project.scripts]
my-pkg = "my_pkg.cli:main"
```

- `pyproject.toml` overrides `Cargo.toml`.
- List fields in `project.dynamic` to pull values from `Cargo.toml`: `version`, `description`, `readme`, `urls`, `authors`, `license`, and `keywords`.
- For CLIs, expose a `#[pyfunction]` and point `[project.scripts]` at it rather than shipping a second compiled Rust binary.

## Linux wheels

PyPI accepts Linux wheels only with `manylinux` or `musllinux` tags indicating the oldest compatible C library.

- Build inside a manylinux container or with `--zig`; plain desktop Linux builds link a newer glibc and emit an unpublishable `linux` tag.
- Use `PyO3/maturin-action@v1` with `manylinux: auto` or an explicit version such as `2_28`.
- Target `manylinux2014` as Rust's oldest supported glibc baseline and `musllinux_1_2` for musl.
- Pass `--compatibility pypi` to fail builds that produce tags PyPI rejects.
- Install `maturin[patchelf]` when `--auditwheel repair`, the default, bundles linked shared libraries into wheels.

```bash
docker run --rm -v "$(pwd)":/io ghcr.io/pyo3/maturin build --release
```

## Cross-compiling

```bash
rustup target add aarch64-unknown-linux-gnu
uv run --with 'maturin[zig]' maturin build --release --target aarch64-unknown-linux-gnu --zig
```

- Use `--zig` to link Linux targets against a chosen glibc version via `zig cc` without containers.
- `abi3` and `abi3t` cross-builds need no target Python installation. Version-specific cross-builds require `PYO3_CROSS_LIB_DIR`, plus `PYO3_CROSS_PYTHON_VERSION` when that directory contains multiple versions.
- Cross-compile Windows targets from Linux or macOS with `cargo-xwin`, noting that downloading Microsoft's SDK requires accepting Microsoft's license.
- Set minimum macOS versions with `MACOSX_DEPLOYMENT_TARGET` or in `pyproject.toml`:

```toml
[tool.maturin.target.aarch64-apple-darwin]
macos-deployment-target = "11.0"
```

## Build options

```toml
[tool.maturin]
profile = "release"
strip = true
features = ["pyo3/abi3-py311"]
```

- Enable `strip = true` or `--strip` to shrink wheels.
- Set `editable-profile = "dev"` for faster editable installs, since `pip install` and `uv sync` default to release mode.
- Pass `-f` / `--find-interpreter` to build across installed interpreters, or `-i python3.13` to build for one.
- Gate version-specific Cargo features with `{ feature = "pyo3/abi3-py311", python-version = ">=3.11" }`.

## Profile-guided optimization

```toml
[tool.maturin]
pgo-command = "python -m pytest tests/benchmarks"
pgo-dependency-group = "bench"
```

Install `llvm-tools` via `rustup component add llvm-tools`, then run `maturin build --release --pgo` to build an instrumented wheel, execute `pgo-command`, and rebuild with the recorded profile.

## SBOM

maturin embeds a CycloneDX SBOM of Rust dependencies at `<name>.dist-info/sboms/<crate>.cyclonedx.json` by default.

```toml
[tool.maturin.sbom]
rust = true
auditwheel = true
include = ["sboms/vendor.cdx.json"]
```

- Set `auditwheel = true` to add a second SBOM for shared libraries bundled during repair.
- Use `include` to embed custom SBOM files, or set `rust = false` to disable the Rust SBOM.

## Publishing

```bash
uv publish dist/*
```

- Build wheels and sdists in CI, then upload artifacts together in one release job.
- Configure PyPI trusted publishing so GitHub workflows upload via `uv publish --trusted-publishing always` without stored API tokens.
- Use `maturin publish` with `MATURIN_PYPI_TOKEN` only for manual single-machine releases.
- Set `SOURCE_DATE_EPOCH` for reproducible wheel timestamps.
