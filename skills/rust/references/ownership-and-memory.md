# Rust ownership and memory

Control ownership, interior mutability, layout, and allocations to keep hot paths lean and predictable.

## Borrowing, lifetimes, and ownership

- Prefer `&[T]`, `&str`, and `&Path`—or `impl AsRef<Path>`—over `&Vec<T>`, `&String`, and `&PathBuf`. Deref coercion handles `Vec<T>`, `String`, `Box<[T]>`, and `Arc<[T]>`.
- Accept owned `T` or `impl Into<String>` when storing values in structs so callers choose whether to move or clone.
- Use `std::borrow::Cow<'a, T>` when values are sometimes borrowed and sometimes owned—such as `Cow<'static, str>` or `Cow<'a, [u8]>`. Skip `Cow` when values are consistently owned or consistently borrowed.
- Rely on lifetime elision rules and use anonymous `'_` in `impl` headers, return types, and `Cow<'_, str>` with `impl AsRef<str>`. Write explicit `'a` only for structs storing references, `'static`, or ambiguous multi-input lifetimes.

## Shared ownership and interior mutability

- Prefer `std::rc::Rc<T>` over `std::sync::Arc<T>` in single-threaded code to avoid atomic reference counting. Default to `Arc<T>` in libraries with unknown threading models, and hoist `Arc::clone` outside hot loops.
- Use `std::cell::RefCell<T>`—often as `Rc<RefCell<T>>`—for single-threaded interior mutability. Use `try_borrow` and `try_borrow_mut` when avoiding runtime panics.
- Recover poisoned `std::sync::Mutex` locks with `.unwrap_or_else(|e| e.into_inner())` when invariants allow recovery.
- Consider `parking_lot::Mutex` and `parking_lot::RwLock` for 1-byte unpoisoned locks, writer fairness, and `upgradable_read()` + `upgrade()`.
- Use `std::sync::RwLockWriteGuard::downgrade`—stable since Rust 1.92—to keep reading after a write without releasing the lock to other writers.
- Prefer `Mutex` over `RwLock` when writes exceed ~20% of operations or critical sections are brief.

## Sizing, `Copy`, `Clone`, and `Box`

- Derive `Copy` for trivial types of 16 bytes or less; benchmark between 17 and 64 bytes; omit `Copy` above 64 bytes.
- Implement `Clone::clone_from(&mut self, source: &Self)` manually on structs holding heap buffers so repeated clones reuse capacity, and skip transient cache fields when appropriate.
- Box values moved frequently at 128–512 bytes, borrow or box above 512 bytes, and box above 4 KB.
- Box oversized enum variants—typically above 128 bytes when sibling variants are small—and enable `[lints.clippy] large_enum_variant = "warn"`.
- Convert fixed-size `Vec<T>` and `String` values to `Box<[T]>` and `Box<str>` with `into_boxed_slice()` and `into_boxed_str()`, saving 8 bytes per value on 64-bit targets. Call `shrink_to_fit()` first if excess capacity exists.
- Order struct fields from largest alignment to smallest to reduce padding, pack boolean flags with `bitflags`, and use `std::num::NonZero*` so `Option<NonZeroU64>` stays 8 bytes via niche optimization.
- Pin hot struct sizes at compile time with built-in const assertions:

```rust
const _: () = assert!(std::mem::size_of::<PacketHeader>() == 32);
```

## Collections, strings, and arenas

| Type or crate | Layout on 64-bit | Use when |
|---|---|---|
| `Vec::with_capacity` / `HashMap::with_capacity` | Standard heap | Size or upper bound is known upfront |
| `smallvec::SmallVec<[T; N]>` | Inline up to `N`, spills to heap | Usually small lists such as 2–8 elements; `tinyvec` is the `#![forbid(unsafe_code)]` alternative |
| `arrayvec::ArrayVec<T, N>` / `ArrayString<N>` | Stack only | Strict upper bound and zero heap allocation; use `try_push` to avoid panics |
| `thin_vec::ThinVec<T>` | 8 bytes; `Option<ThinVec<T>>` is 8 bytes | Mostly empty vectors inside dense structs; avoid in hot loops due to header indirection |
| `compact_str::CompactString` | 24 bytes, 24 bytes inline | Many short strings; avoid at public crate boundaries |
| `ecow::EcoString` | 16 bytes, 15 bytes inline | Frequently cloned short strings with copy-on-write |
| `bumpalo::Bump` | Contiguous arena | Short-lived batch allocations such as parsers and ASTs; reset in `O(1)` via `thread_local!` scratch arenas |
| `bytes::Bytes` and `memchr` | Refcounted zero-copy slices | Network frames and SIMD-accelerated byte scanning |

- Reuse heap allocations across loop iterations with `clone_from`, `clear()`, `truncate()`, and `BufWriter::with_capacity`.
- Format into reusable buffers using `std::fmt::Write` for `String` and `std::io::Write` for `Vec<u8>` instead of calling `format!` in loops.
