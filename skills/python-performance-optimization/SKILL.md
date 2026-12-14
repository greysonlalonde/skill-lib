---
name: python-performance-optimization
description: Profile and optimize Python code on Python 3.11 to 3.15. Covers timing and benchmarking, CPU profiling with cProfile, Python 3.15 profiling.sampling, py-spy and line_profiler, memory profiling with tracemalloc and memray, container and caching choices, NumPy, processes, subinterpreters, free-threaded Python, and database and file I/O. Use when Python code is slow, consumes excessive memory, or needs benchmarks, and before making any change for speed.
---

# Python performance optimization

Profile Python code before optimizing, then target measured bottlenecks. Speed ratios in this skill reflect measurements on Python 3.11, 3.13, and 3.15.

## Method

1. **State a numeric target**, such as reducing a 40 s report to 5 s, so optimization has a clear stopping point.
2. **Measure end-to-end** on realistic inputs before editing code.
3. **Profile** to locate actual CPU or memory hotspots instead of guessing.
4. **Fix the single largest bottleneck** first.
5. **Measure again** on identical inputs; revert changes that do not produce measurable gains.
6. **Verify identical outputs** before and after changes, and stop once the target is met.

## Computing vs. waiting

Compare `time.perf_counter()` against `time.process_time()` before choosing a tool:

| Observation | Diagnosis | Next step |
|---|---|---|
| CPU time close to wall time | CPU-bound | Profile CPU, then optimize algorithms, containers, or NumPy |
| CPU time far below wall time | Waiting on I/O, network, database, or locks | Optimize queries, batching, connection reuse, or async I/O |
| Memory near machine limits | Swapping or heavy GC | Profile allocations, stream data, and bound caches |

## Where the gains are

Work from top to bottom and stop when the target is met:

| Change | Typical gain |
|---|---|
| Do less work: skip, filter early, short-circuit | Unbounded |
| Better algorithm or container, such as a `dict` or `set` instead of nested loops | 10x to 1000x+ |
| Batch queries into one `JOIN` or `IN`, and batch writes into one transaction | 10x to 100x |
| Cache repeated pure computations | Full cost of repeat calls |
| Run concurrent I/O with `asyncio` or threads | Up to concurrency factor |
| Vectorize numeric loops with NumPy | 10x to 100x |
| Spread CPU work across cores | Up to core count |
| Rewrite hot loops in Rust or C | 10x to 100x |
| Micro-optimizations: comprehensions, local aliases, manual inlining | 1.01x to 1.5x |

## Core rules

- Record before-and-after measurements alongside optimizations, including Python version and input size.
- Profile realistic data sizes; code that runs fast on 10 rows often dominates at 1,000,000 rows.
- Focus on hot paths: a 2x gain on 1% of runtime saves 0.5%.
- Reduce total work before micro-tuning individual statements.
- Give caches explicit size limits and invalidation rules.
- Batch round trips across database queries, writes, network calls, and syscalls.
- Build strings from many pieces with `"".join(parts)` rather than `+=` in loops.
- Keep code readable wherever profiles show negligible cost.

## Startup time

- Inspect import durations with `python -X importtime -c "import mypackage"`.
- Defer heavy imports inside rarely called functions, or use Python 3.15+ `lazy import heavy_module`.

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| CPU profiling with `cProfile`, `profiling.sampling`, `py-spy`, and `line_profiler` | [references/cpu-profiling.md](references/cpu-profiling.md) |
| Memory profiling with `tracemalloc` and `memray`, leaks, streaming, `__slots__`, and caches | [references/memory.md](references/memory.md) |
| Containers, caching, C built-ins, NumPy, string building, and low-yield tips | [references/code-patterns.md](references/code-patterns.md) |
| Multi-core processes, subinterpreters, free-threaded Python, and I/O threads | [references/parallelism.md](references/parallelism.md) |
| Batch transactions, N+1 queries, indexes, connection pooling, and file I/O | [references/io-and-databases.md](references/io-and-databases.md) |
| Microbenchmarking with `timeit` and `pytest-benchmark` | [references/benchmarking.md](references/benchmarking.md) |
