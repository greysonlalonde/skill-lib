# skill-lib

agent skills for code conventions, docs, language-specific workflows.

These are conventions, design patterns, and engineering idioms I find most language models hamfist, mixed with ones I arbitrarily prefer in projects.

## Skills

### General

| Skill | Coverage |
|---|---|
| [docs-writing](skills/docs-writing/SKILL.md) | Docstrings, comments, READMEs, CHANGELOGs |
| [git-conventions](skills/git-conventions/SKILL.md) | Commits, PRs, branch names |

### Python

| Skill | Coverage |
|---|---|
| [python-anti-patterns](skills/python-anti-patterns/SKILL.md) | Runtime traps, naming, errors, logging, security, design |
| [python-async-patterns](skills/python-async-patterns/SKILL.md) | Concurrency, timeouts, cancellation, queues, async testing |
| [python-performance-optimization](skills/python-performance-optimization/SKILL.md) | Benchmarking, profiling, containers, NumPy, parallelism, I/O |
| [python-project-setup](skills/python-project-setup/SKILL.md) | `pyproject.toml` baseline for uv, ruff, ty, pytest 9, commitizen |
| [python-testing-patterns](skills/python-testing-patterns/SKILL.md) | Pytest layouts, fixtures, mocking, Hypothesis, CI |
| [python-type-safety](skills/python-type-safety/SKILL.md) | PEP 695 generics, protocols, decorators, overloads, narrowing, data modeling |

### Rust

| Skill | Coverage |
|---|---|
| [rust](skills/rust/SKILL.md) | Rust 1.100 + 2024 idioms, ownership, errors, API design, anti-patterns |
| [rust-async](skills/rust-async/SKILL.md) | Tokio runtime, lock safety, JoinSet, select!, channels, streams, async traits |
| [rust-performance](skills/rust-performance/SKILL.md) | Profiling, iterators, buffer reuse, arenas, SIMD, cache layout, LTO/PGO |
| [rust-project-setup](skills/rust-project-setup/SKILL.md) | `Cargo.toml` profiles, workspaces, Clippy lints, naming, crates.io metadata |
| [rust-pyo3](skills/rust-pyo3/SKILL.md) | Building Python extensions with PyO3 0.30 + maturin |
| [rust-testing](skills/rust-testing/SKILL.md) | Unit, integration, Tokio, mockall, proptest, doctests, Criterion benchmarks |

## Install

Add `greysonlalonde/skill-lib` as a plugin marketplace in claude code, cursor, or codex

## Development

```bash
uv sync
uv run pytest
uv run skill-lib create my-skill --description "Covers X. Use when Y."
```
