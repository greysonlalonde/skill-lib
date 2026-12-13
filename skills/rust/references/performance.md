# Rust performance and compiler optimization

Profile before optimizing, then apply idiomatic iteration, data layout, and compiler tuning to measured bottlenecks.

## Profiling and benchmarking

- Measure release builds against real workloads before changing code:
  - CPU flamegraphs: `cargo flamegraph` or `perf record -g` with `inferno-collapse-perf` and `inferno-flamegraph`
  - macOS time and allocations: `cargo instruments -t time` and `cargo instruments -t alloc`
  - Heap profiling: `dhat` with `#[global_allocator] static ALLOC: dhat::Alloc = dhat::Alloc;`
  - Microbenchmarks: `criterion`
- Always import `std::hint::black_box`—`criterion::black_box` is deprecated since Criterion 0.6. Wrap both constant inputs and computed outputs, and keep setup outside `b.iter`.
- Check `FxHashMap` or `AHashMap` when non-cryptographic hashing dominates, and `rayon` `par_iter()` for CPU-bound data parallelism.

## Iteration and buffer reuse

- Keep iterator chains lazy and collect at most once at the end, or return `impl Iterator<Item = ...>` so callers choose whether to allocate.
- Use `HashMap::entry` and `BTreeMap::entry`—`.or_insert`, `.or_insert_with`, `.or_default`, `.and_modify`, `.or_insert_with_key`—to avoid double lookups.
- Reuse allocations across iterations with `.drain(range)`, `.extend(iter)`, `.extend_from_slice(&[T])`, and `Vec::append`. Unlike `std::mem::take`, `drain` preserves capacity.
- Use `buf.clear(); buf.extend(iter);` on stable Rust; `Iterator::collect_into()` remains nightly-only as of Rust 1.100.
- Avoid `Iterator::chain()` in hot inner loops because each `.next()` call branches; use separate loops or pre-combined slices instead.

## Bounds checks, SIMD, and cache layout

- Eliminate bounds checks safely using `.iter().zip()`, `.enumerate()`, `.windows(n)`, `.chunks_exact(n)`, `.split_at()`, and slice patterns such as `let [a, b, rest @ ..] = data else { ... };`.
- Use `get_unchecked` only in proven hot loops after asserting bounds upfront with a `// SAFETY:` comment; verify bounds-check removal with `cargo asm --release`.
- Use Struct of Arrays layout instead of Array of Structs when hot loops touch a subset of fields, replace pointer-chasing linked structures with contiguous `Vec` indices, and tile matrix loops for L1 cache.
- Pad contended atomics to 64-byte cache lines with `#[repr(C, align(64))]` to prevent false sharing. Measure cache misses with `perf stat -e L1-dcache-loads,L1-dcache-load-misses,LLC-loads,LLC-load-misses`.
- On stable Rust, use iterators and `chunks_exact` for auto-vectorization, the `wide` crate for portable SIMD, or `is_x86_feature_detected!` with `#[target_feature(enable = "avx2")]` for runtime dispatch. On nightly, use `#![feature(portable_simd)]` and `slice.as_simd::<N>()`.

## Inlining and branch hints

- Mark small cross-crate hot functions `#[inline]`. Inlining is non-transitive, so inner helpers need their own attribute when crossing crate boundaries.
- Reserve `#[inline(always)]` for benchmark-proven hot loops and tiny primitives; overuse bloats binaries and hurts instruction cache.
- Mark error-construction helpers, `panic!` wrappers returning `!`, and fallback paths `#[cold]` and `#[inline(never)]` to keep hot paths compact.
- Call `std::hint::cold_path()`—stable since Rust 1.95—at the start of rare branches, or structure code with early returns and common `match` arms first. Never use `std::intrinsics::{likely, unlikely}`.
- Inspect codegen and binary size with `cargo asm --rust`, `cargo bloat --release --crates`, and `cargo rustc --release -- --emit=asm`.

## Compiler and build tuning

- Leave `lto = false` in library crates published to crates.io so downstream binaries control link-time optimization.
- For release binaries, set `lto = "thin"` for faster builds or `lto = "fat"` with `codegen-units = 1` for peak speed. Use `opt-level = "s"` or `"z"` for size-constrained targets, and override slow dependencies with `[profile.release.package.<crate>]`.
- Create a profiling profile inheriting from `release` with `debug = true` and `strip = false` so flamegraphs keep symbols.
- Target local hardware via `.cargo/config.toml` `rustflags = ["-C", "target-cpu=native"]`, or ship portable baselines such as `x86-64-v3`. Inspect enabled features with `rustc --print cfg -C target-cpu=native | grep target_feature`.
- Apply profile-guided optimization for CPU-bound production binaries:

```bash
RUSTFLAGS="-Cprofile-generate=/tmp/pgo" cargo build --release
./target/release/app --representative-workload
llvm-profdata merge -o /tmp/pgo/merged.profdata /tmp/pgo
RUSTFLAGS="-Cprofile-use=/tmp/pgo/merged.profdata" cargo build --release
```
