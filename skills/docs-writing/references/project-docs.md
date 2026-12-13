# READMEs and CHANGELOGs

Structure READMEs and CHANGELOGs consistently in any language. Describe what users can do and what they get, omitting internal details. Replace the Python example commands below with the project's own installation and test commands.

## README

````markdown
# Project Name

State what the project does in one or two sentences.

## Installation

```bash
uv add myproject
```

## Quick Start

```python
from myproject import Client

client = Client(api_key="...")
result = client.process(data)
```

## Configuration

List environment variables and options with their names, types, defaults, and effects.

## Development

```bash
uv sync
uv run pytest
```
````

- Open with what the project does in one or two sentences.
- Show installation and one working example before other sections.
- List settings with their names, types, defaults, and effects.
- Place contributor setup in a separate section at the end.

## CHANGELOG

Use [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

```markdown
# Changelog

## [Unreleased]

### Added
- `retry` decorator for sync and async functions.

## [1.2.0] - 2026-12-09

### Changed
- `chunk` returns lists instead of tuples.

### Deprecated
- `get_json` is deprecated. Use `fetch_json`. Version 2.0 removes `get_json`.

### Removed
- Python 3.10 support.

### Fixed
- `chunk` no longer drops the last partial list.

### Security
- `load_config` no longer executes code found in a configuration file.
```

- List newest releases first, keeping `[Unreleased]` at the top.
- Format release headings with the bracketed version followed by the date as `YYYY-MM-DD`.
- Use only these six group names: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, and `Security`. Omit empty groups.
- State user-visible changes in entries, omitting internal details and commit hashes.
- Name replacements and removal versions in `Deprecated` entries.
- Rename `[Unreleased]` to the version and date at release, and add a new empty `[Unreleased]` heading.
