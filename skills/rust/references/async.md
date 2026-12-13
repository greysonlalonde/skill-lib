# Rust async patterns

Write deadlock-free, cancel-safe Tokio async code with bounded concurrency and native async traits.

## Runtime and blocking work

- Configure Tokio with `#[tokio::main]`, `#[tokio::main(flavor = "current_thread")]` for single-threaded tools, or `tokio::runtime::Builder` when tuning `worker_threads` and `max_blocking_threads`.
- Keep CPU work above ~1 ms off async worker threads by offloading to `tokio::task::spawn_blocking`—or a dedicated `rayon` pool invoked via `spawn_blocking`.
- Use `tokio::fs` for async file I/O; note it dispatches onto `spawn_blocking` internally, so batch many small file reads with `try_join_all`. `std::fs` is fine before runtime startup or for rare microsecond operations.
- Never hold `std::sync::Mutex` or `RwLock` guards across `.await` points; drop the guard or clone needed data out before awaiting. Minimize `tokio::sync::Mutex` lock scopes across slow I/O, and enable `clippy::await_holding_lock = "deny"` and `clippy::await_holding_refcell_ref = "deny"`.

## Concurrency, selection, and shutdown

- Use `tokio::join!` for concurrent infallible futures, `tokio::try_join!` for fail-fast fallible futures, and `tokio::task::JoinSet` for dynamic task groups. Dropping a `JoinHandle` detaches a task, whereas dropping a `JoinSet` aborts remaining tasks.
- Use `tokio::select!` for racing and timeouts. Remember `select!` picks randomly among ready branches unless `biased;` is set, supports `if` guards and an `else =>` arm, and requires static branches—use `futures::future::select_all` for dynamic lists.
- Treat cancelled futures—from `select!` or `try_join!`—as dropping at `.await` points; keep operations cancel-safe and use `Drop` guards for guaranteed cleanup.
- Propagate graceful shutdown with `tokio_util::sync::CancellationToken`, using `.child_token()` for hierarchical scopes, `.drop_guard()` for RAII cancellation, and `tokio::signal::ctrl_c()` at process boundaries.

## Channels

| Channel | Pattern | Key details |
|---|---|---|
| `tokio::sync::mpsc` | Bounded work queues with backpressure | Use `tx.reserve().await?` to build expensive messages after reserving capacity; use `tx.downgrade()` for a `WeakSender` that does not keep channels open; never use `std::sync::mpsc` inside async tasks |
| `tokio::sync::oneshot` | Single request-response | Check `tx.is_closed()` or await `tx.closed()` to skip work when receivers drop |
| `tokio::sync::broadcast` | Multi-consumer pub/sub | Wrap large or non-`Clone` payloads in `Arc`; handle `RecvError::Lagged(count)`; `tx.send` errors with zero subscribers |
| `tokio::sync::watch` | Latest-value state sharing | Slow receivers skip stale updates; use `send_if_modified` to avoid spurious wakeups; never hold `rx.borrow()` guards across `.await`—clone via `rx.borrow_and_update().clone()` |

## Streams

- Use `futures::Stream` with `StreamExt`, `TryStreamExt`, `tokio_stream::wrappers`, or `async_stream::try_stream!` instead of collecting `Vec<Future>`.
- Bound concurrent stream processing with `.buffer_unordered(n)` or `.buffered(n)`, and terminate streams on shutdown with `.take_until(token.cancelled())`.
- Pin `!Unpin` streams once at the consumer with `std::pin::pin!` instead of returning `Pin<Box<dyn Stream>>` from every producer.

## Async traits

- Use native `async fn` in traits on Rust 1.75+ for zero-allocation static dispatch.
- Because return-type notation for `Send` bounds remains unstable on stable Rust, desugar public library trait methods that must be `Send` to explicit `-> impl Future<Output = ...> + Send`—or generate both variants with `trait_variant`.
- When dynamic dispatch via `dyn Trait` is required, use `#[async_trait::async_trait]` in application code, wrap a private erased trait to keep the public trait zero-allocation, or use enum dispatch for closed sets of implementations.
