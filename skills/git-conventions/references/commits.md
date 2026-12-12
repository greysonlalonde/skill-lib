# Git commit messages and pull request titles

Use Conventional Commits 1.0.0 for commit messages and pull request titles.

## Format

```text
<type>(<scope>): <description>

<body>

<footers>
```

Only subject lines are required. Place a blank line before optional bodies and footers.

```text
fix(chunk): keep last partial list
```

- Write `type` in lowercase from the table below.
- Add an optional `scope` for the changed package, crate, or module, such as `fix(parser): ...`.
- Place `!` before the colon to mark breaking changes, such as `feat!: drop python 3.11 support`.
- Keep commits focused on one logical change. Split unrelated changes into separate commits.

## Types

| Type | Use for | Version bump |
|---|---|---|
| `feat` | User-visible new behavior | Minor |
| `fix` | Bug fix | Patch |
| `perf` | Faster or smaller code with unchanged behavior | Patch |
| `refactor` | Code restructuring with unchanged behavior | Patch |
| `revert` | Undoing an earlier commit | Patch |
| `docs` | Documentation only | None |
| `test` | Tests only | None |
| `ci` | CI configuration and scripts | None |
| `style` | Formatting with no code change | None |
| `chore` | Upkeep, such as dependency updates | None |

Choose types by what users observe. Bug fixes that require refactoring are `fix`.

## Subjects

Subjects occupy the first line, with descriptions after the colon and space. Write descriptions as concise phrases rather than full sentences, dropping articles unless removing them hurts clarity.

- Limit subjects to 72 characters.
- Write descriptions in lowercase with no trailing periods. Lowercase product and language names, such as "python", "github actions", and "docker".
- Keep capitals only where lowercase would be wrong or unclear: code identifiers such as `UserService` or `DEFAULT_TIMEOUT`, environment variables, and file names capitalized on disk such as `README.md`.
- Describe changes in concrete words so readers scanning `git log --oneline` understand them without opening diffs.
- Name changed items, such as functions, commands, or settings.
- Use the imperative mood: "add retry decorator", not "added" or "adds".
- Omit filler such as "some", "various", "minor", "small fix", "update code", and "address review comments".
- Do not reference chats, private ticket names, or people who requested changes.

## Pull request titles

Format pull request titles like commit subjects.

## Bodies

Add bodies only when subjects cannot convey what later readers need.

- Explain why changes are needed and how behavior changes. Do not repeat what diffs show.
- Wrap lines at 72 characters.
- Write complete sentences in active voice with established technical terms, no filler, and no parenthetical asides.
- State what breaks and what callers must do for breaking changes.

## Footers

Footers are `Token: value` lines at the end of messages.

| Footer | Use |
|---|---|
| `BREAKING CHANGE: <what breaks and what to do>` | Required for breaking changes without `!`, optional with it |
| `Refs: #123` | Related issue |
| `Closes: #123` | Issue resolved by this commit |
| `Signed-off-by: Name <email>` | Added by `git commit -s` where sign-off is required |

Do not add trailers crediting tools or assistants.

## Before and after

```text
Bad:  fix: fixed stuff
Good: fix(chunk): keep last partial list

Bad:  feat: Added a new retry decorator for functions.
Good: feat: add retry decorator

Bad:  ci: Run Tests On Python 3.15 In GitHub Actions
Good: ci: run tests on python 3.15 in github actions

Bad:  fix(client): rename userservice to accountservice
Good: refactor(client): rename UserService to AccountService

Bad:  refactor: various cleanups from review thread
Good: refactor(client): move header parsing into parse_headers

Bad:  update deps
Good: chore(deps): bump httpx to 0.29
```

With a body and footer:

```text
feat(config)!: read settings from pyproject.toml

Settings in setup.cfg are no longer loaded. Projects that keep settings
there get defaults until migrated.

BREAKING CHANGE: Settings in setup.cfg are ignored. Move the
[tool:myapp] section to [tool.myapp] in pyproject.toml.
```

## Checking

When commitizen is configured:

```bash
uv run cz check --message "feat: add retry decorator"
uv run cz check --rev-range origin/main..HEAD
```