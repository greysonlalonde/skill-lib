# skill-lib

agent skills for code conventions, docs, language-specific workflows.

## Skills

| Skill | Coverage|
|---|---|
| [docs-writing](skills/docs-writing/SKILL.md) | Docstrings, comments, READMEs, CHANGELOGs |
| [git-conventions](skills/git-conventions/SKILL.md) | Commits, PRs, branch names |
| [python-anti-patterns](skills/python-anti-patterns/SKILL.md) | Runtime traps, naming, errors, logging, security, design |
| [python-async-patterns](skills/python-async-patterns/SKILL.md) | Concurrency, timeouts, cancellation, queues, async testing |
| [python-performance-optimization](skills/python-performance-optimization/SKILL.md) | Benchmarking, profiling, containers, NumPy, parallelism, I/O |
| [python-project-setup](skills/python-project-setup/SKILL.md) | `pyproject.toml` baseline for uv, ruff, ty, pytest 9, commitizen |
| [python-testing-patterns](skills/python-testing-patterns/SKILL.md) | Pytest layouts, fixtures, mocking, Hypothesis, CI |
| [python-type-safety](skills/python-type-safety/SKILL.md) | PEP 695 generics, protocols, decorators, overloads, narrowing, `.pyi` stubs |
| [rust](skills/rust/SKILL.md) | Rust 1.100 + 2024 idioms, ownership, error handling, Tokio, Clippy |
| [rust-pyo3](skills/rust-pyo3/SKILL.md) | Building Python extensions with PyO3 0.30 + maturin |

## Install

Add `greysonlalonde/skill-lib` as a plugin marketplace in claude code or cursor

## Development

```bash
uv sync
uv run pytest
uv run skill-lib create my-skill --description "Covers X. Use when Y."
```
