---
name: python-project-setup
description: Standard pyproject.toml configuration and dev dependencies for Python projects using uv, ruff, ty, pytest 9, and commitizen. Use when creating a new Python project, bootstrapping a repository, or configuring pyproject.toml for linting, type checking, testing, or commit checks.
---

# Python project setup

Configure Python projects with one standard `pyproject.toml` baseline for `ruff`, `ty`, `pytest`, and `commitizen`. Copy the sections below unchanged, then set project-specific values such as `known-first-party` and test paths.

## Dev dependencies

```bash
uv add --dev ruff ty pytest pytest-asyncio pytest-xdist pytest-timeout pytest-recording commitizen
```

Install the listed pytest plugins because `addopts` enables their flags.

## Standard `pyproject.toml`

```toml
[tool.ruff.lint]
select = [
    "E",
    "F",
    "B",
    "S",
    "RUF",
    "N",
    "W",
    "I",
    "T",
    "PERF",
    "PIE",
    "TID",
    "ASYNC",
    "RET",
    "D",
    "ANN",    # ty does not enforce annotation presence
    "SIM118",
    "UP006",
    "UP007",
    "UP035",
    "UP037",
    "UP045",
    "UP004",
    "UP008",
    "UP010",
    "UP018",
    "UP031",
    "UP032",
    "I001",
    "I002",
]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.isort]
no-sections = false
case-sensitive = true
combine-as-imports = true
force-single-line = false
force-sort-within-sections = true
known-first-party = []
section-order = ["future", "standard-library", "third-party", "first-party", "local-folder"]
lines-after-imports = 2
split-on-trailing-comma = true

[tool.ruff.lint.pydocstyle]
convention = "google"
ignore-decorators = ["typing.overload"]

[tool.ruff.lint.pycodestyle]
max-doc-length = 80

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "S101"]

[tool.ty.rules]
all = "error"
unsound-assignment = "ignore"  # Avoid false positives on Any from third-party libraries

[tool.pytest]
asyncio_mode = "strict"
asyncio_default_fixture_loop_scope = "function"
addopts = [
    "--tb=short",
    "-n", "auto",
    "--timeout=60",
    "--dist=loadfile",
    "--max-worker-restart=2",
    "--block-network",
    "--import-mode=importlib",
]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]

[tool.commitizen]
name = "cz_customize"
version_provider = "scm"
tag_format = "$version"
allowed_prefixes = ["Merge", "Revert"]
changelog_incremental = true
update_changelog_on_bump = false

[tool.commitizen.customize]
schema = "<type>(<scope>): <description>"
schema_pattern = "^(feat|fix|refactor|perf|test|docs|chore|ci|style|revert)(\\(.+\\))?!?: .{1,72}(\\n|$)"
bump_pattern = "^(feat|fix|perf|refactor|revert)"
bump_map = { feat = "MINOR", fix = "PATCH", perf = "PATCH", refactor = "PATCH", revert = "PATCH" }
info = "Commits must follow Conventional Commits 1.0.0."
```

## Configuration notes

- Set `known-first-party` to the project package names and align `[tool.ruff.lint.per-file-ignores]` to the test directory path, such as `"tests/**"` or `"src/tests/**"`.
- Run `uv run ruff check --fix` before `uv run ruff format` so `I001` applies two blank lines after imports before formatting runs.
- Rewrite relative imports manually because `TID252` provides no autofix.
- Add `# noqa: T201` or a targeted per-file ignore on CLI entry points that intentionally call `print`.
- Lower only a specific noisy `ty` rule rather than dropping `all = "error"`. Keeping `unsound-assignment` ignored lets third-party `Any` values such as SQLAlchemy `mapped_column` assign cleanly while `unsound-return` catches functions returning `Any`.
- Do not combine pytest 9 native `[tool.pytest]` with legacy `[tool.pytest.ini_options]`. Enable `strict = true` only when pinning pytest.
- Keep `(\\n|$)` in `schema_pattern` so commit subjects enforce the 72-character limit while permitting commit bodies, and use bare version tags such as `1.3.0`.

## Verification commands

```bash
uv run ruff check --fix
uv run ruff format
uv run ty check
uv run pytest
```
