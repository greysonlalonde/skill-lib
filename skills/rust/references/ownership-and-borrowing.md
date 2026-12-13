# Ownership and borrowing

Manage borrowing, lifetimes, shared ownership, interior mutability, and value sizing idiomatically.

## Borrowing, lifetimes, and ownership

- Prefer `&[T]`, `&str`, and `&Path`, or `impl AsRef<Path>`, over `&Vec<T>`, `&String`, and `&PathBuf`. Deref coercion handles `Vec<T>`, `String`, `Box<[T]>`, and `Arc<[T]>`.
- Accept owned `T` or `impl Into<String>` when storing values in structs so callers choose whether to move or clone.
- Use `std::borrow::Cow<'a, T>` when values are sometimes borrowed and sometimes owned, such as `Cow<'static, str>` or `Cow<'a, [u8]>`. Skip `Cow` when values stay consistently owned or consistently borrowed.
- Rely on lifetime elision rules and use anonymous `'_` in `impl` headers, return types, and `Cow<'_, str>` with `impl AsRef<str>`. Write explicit `'a` only for structs storing references, `'static`, or ambiguous multi-input lifetimes.

## Shared ownership and interior mutability

- Prefer `std::rc::Rc<T>` over `std::sync::Arc<T>` in single-threaded code to avoid atomic reference counting. Default to `Arc<T>` in libraries with unknown threading models, and hoist `Arc::clone` outside hot loops.
- Use `std::cell::RefCell<T>`, often as `Rc<RefCell<T>>`, for single-threaded interior mutability. Use `try_borrow` and `try_borrow_mut` to avoid runtime panics.
- Recover poisoned `std::sync::Mutex` locks with `.unwrap_or_else(|e| e.into_inner())` when invariants permit recovery.
- Consider `parking_lot::Mutex` and `parking_lot::RwLock` for 1-byte unpoisoned locks, writer fairness, and `upgradable_read()` with `upgrade()`.
- Use `std::sync::RwLockWriteGuard::downgrade`, stable since Rust 1.92, to keep reading after a write without releasing the lock to other writers.
- Prefer `Mutex` over `RwLock` when writes exceed roughly 20% of operations or critical sections stay brief.

## Sizing, `Copy`, `Clone`, and `Box`

- Derive `Copy` for trivial types of 16 bytes or less, benchmark between 17 and 64 bytes, and omit `Copy` above 64 bytes.
- Implement `Clone::clone_from(&mut self, source: &Self)` manually on structs holding heap buffers so repeated clones reuse capacity, skipping transient cache fields when appropriate.
- Box values moved frequently at 128 to 512 bytes, borrow or box above 512 bytes, and box above 4 KB.
- Box oversized enum variants, typically above 128 bytes when sibling variants are small, and enable `[lints.clippy] large_enum_variant = "warn"`.
