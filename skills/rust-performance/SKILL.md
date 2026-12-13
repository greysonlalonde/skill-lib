---
name: rust-performance
description: Profile and optimize Rust code on Rust 1.100 and Edition 2024. Covers flamegraphs, dhat heap profiling, Criterion benchmarks, iterator fusion, allocation reuse, specialized containers and arenas, bounds-check elimination, cache layout, SIMD, inlining, branch hints, and LTO/PGO build tuning. Use when Rust code is slow, allocates heavily, or needs profiling and optimization.
---

# Rust performance

Profile release builds before optimizing, then apply idiomatic iteration, allocation control, data layout, and compiler tuning to measured bottlenecks.

## Profiling and benchmarking

Do not add `unsafe` indexing, custom containers, `#[inline(always)]`, object pools, or manual SIMD without measurement. Write clear idiomatic Rust first, profile release builds against real workloads, optimize one bottleneck at a time, and record benchmark evidence on non-obvious optimizations:

- CPU flamegraphs: `cargo flamegraph` or `perf record -g` with `inferno-collapse-perf` and `inferno-flamegraph`
- macOS time and allocations: `cargo instruments -t time` and `cargo instruments -t alloc`
- Heap profiling: `dhat` with `#[global_allocator] static ALLOC: dhat::Alloc = dhat::Alloc;`
- Microbenchmarks: `criterion` using `std::hint::black_box` instead of deprecated `criterion::black_box`, wrapping both constant inputs and computed outputs while keeping setup outside `b.iter`
- Fast hashing and data parallelism: check `FxHashMap` or `AHashMap` when non-cryptographic hashing dominates, and `rayon` `par_iter()` for CPU-bound workloads

## Iteration and buffer reuse

Prefer iterators over manual indexing, avoid intermediate `.collect()` calls, and reuse pre-allocated buffers instead of calling `format!` in loops:

```rust
use std::fmt::Write;

// Bad: manual bounds-checked indexing
fn dot_product_bad(a: &[f64], b: &[f64]) -> f64 {
    let mut sum = 0.0;
    for i in 0..a.len().min(b.len()) {
        sum += a[i] * b[i];
    }
    sum
}

// Good: safe, vectorizable iterator chain
fn dot_product(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(&x, &y)| x * y).sum()
}

// Bad: allocates an intermediate Vec to check existence
let valid: Vec<_> = items.iter().filter(|i| i.is_valid()).collect();
let has_any = !valid.is_empty();

// Good: short-circuits with zero allocation
let has_any = items.iter().any(Item::is_valid);

// Bad: allocates a new String on each iteration
for event in events {
    let line = format!("[{}] {}", event.level, event.message);
    logger.log(&line);
}

// Good: reuses one pre-allocated buffer
let mut buf = String::with_capacity(256);
for event in events {
    buf.clear();
    let _ = write!(buf, "[{}] {}", event.level, event.message); // INTENTIONAL: writing to String is infallible
    logger.log(&buf);
}
```

- Keep iterator chains lazy and collect at most once at the end, or return `impl Iterator<Item = ...>` so callers choose whether to allocate.
- Use `HashMap::entry` and `BTreeMap::entry` methods such as `.or_insert`, `.or_insert_with`, `.or_default`, `.and_modify`, and `.or_insert_with_key` to avoid double lookups.
- Reuse allocations across iterations with `.drain(range)`, `.extend(iter)`, `.extend_from_slice(&[T])`, `Vec::append`, `clear()`, `truncate()`, `clone_from`, and `BufWriter::with_capacity`. Unlike `std::mem::take`, `drain` preserves capacity.
- Use `buf.clear(); buf.extend(iter);` on stable Rust because `Iterator::collect_into()` remains nightly-only as of Rust 1.100.
- Avoid `Iterator::chain()` in hot inner loops because `.next()` branches; use separate loops or pre-combined slices instead.
- Format into reusable buffers using `std::fmt::Write` for `String` and `std::io::Write` for `Vec<u8>`.

## Collections, memory layout, and arenas

| Type or crate | Layout on 64-bit | Use when |
|---|---|---|
| `Vec::with_capacity` / `HashMap::with_capacity` | Standard heap | Size or upper bound is known upfront |
| `smallvec::SmallVec<[T; N]>` | Inline up to `N`, spills to heap | Small lists such as 2 to 8 elements; `tinyvec` is the `#![forbid(unsafe_code)]` alternative |
| `arrayvec::ArrayVec<T, N>` / `ArrayString<N>` | Stack only | Strict upper bound and zero heap allocation; use `try_push` to avoid panics |
| `thin_vec::ThinVec<T>` | 8 bytes; `Option<ThinVec<T>>` is 8 bytes | Mostly empty vectors inside dense structs; avoid in hot loops due to header indirection |
| `compact_str::CompactString` | 24 bytes, 24 bytes inline | Many short strings; avoid at public crate boundaries |
| `ecow::EcoString` | 16 bytes, 15 bytes inline | Frequently cloned short strings with copy-on-write |
| `bumpalo::Bump` | Contiguous arena | Short-lived batch allocations such as parsers and ASTs; reset in `O(1)` via `thread_local!` scratch arenas |
| `bytes::Bytes` and `memchr` | Refcounted zero-copy slices | Network frames and SIMD-accelerated byte scanning |

- Convert fixed-size `Vec<T>` and `String` values to `Box<[T]>` and `Box<str>` with `into_boxed_slice()` and `into_boxed_str()`, saving 8 bytes per value on 64-bit targets. Call `shrink_to_fit()` first if excess capacity exists.
- Order struct fields from largest alignment to smallest to reduce padding, pack boolean flags with `bitflags`, and use `std::num::NonZero*` so `Option<NonZeroU64>` stays 8 bytes via niche optimization.
- Pin hot struct sizes at compile time with const assertions:

```rust
const _: () = assert!(std::mem::size_of::<PacketHeader>() == 32);
```

## Bounds checks, SIMD, and cache layout

- Eliminate bounds checks safely using `.iter().zip()`, `.enumerate()`, `.windows(n)`, `.chunks_exact(n)`, `.split_at()`, and slice patterns such as `let [a, b, rest @ ..] = data else { ... };`.
- Use `get_unchecked` only in proven hot loops after asserting bounds upfront with a `// SAFETY:` comment; verify bounds-check removal with `cargo asm --release`.
- Use Struct of Arrays layout instead of Array of Structs when hot loops touch a subset of fields, replace pointer-chasing linked structures with contiguous `Vec` indices, and tile matrix loops for L1 cache.
- Pad contended atomics to 64-byte cache lines with `#[repr(C, align(64))]` to prevent false sharing, and measure cache misses with `perf stat -e L1-dcache-loads,L1-dcache-load-misses,LLC-loads,LLC-load-misses`.
- On stable Rust, use iterators and `chunks_exact` for auto-vectorization, the `wide` crate for portable SIMD, or `is_x86_feature_detected!` with `#[target_feature(enable = "avx2")]` for runtime dispatch. On nightly, use `#![feature(portable_simd)]` and `slice.as_simd::<N>()`.

## Inlining and branch hints

- Mark small cross-crate hot functions `#[inline]`. Because inlining is non-transitive, inner helpers need their own attribute when crossing crate boundaries.
- Reserve `#[inline(always)]` for benchmark-proven hot loops and tiny primitives; overuse bloats binaries and hurts instruction cache.
- Mark error-construction helpers, `panic!` wrappers returning `!`, and fallback paths `#[cold]` and `#[inline(never)]` to keep hot paths compact.
- Call `std::hint::cold_path()`, stable since Rust 1.95, at the start of rare branches, or structure code with early returns and common `match` arms first. Never use `std::intrinsics::{likely, unlikely}`.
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
