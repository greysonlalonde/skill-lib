# Git branches

Use lowercase type prefixes and kebab-case slugs for branch names.

## Format

```text
<type>/<description>
<type>/<issue>-<description>
```

```text
fix/keep-last-partial-list
fix/123-keep-last-partial-list
```

- Write `type` in lowercase from the table below.
- Separate `type` and `description` with one forward slash.
- Prefix `description` with an issue or ticket ID only when a repository tracks work by ID.
- Keep branches focused on one logical change.

## Types

| Type | Use for |
|---|---|
| `feat` | User-visible new behavior |
| `fix` | Bug fix |
| `hotfix` | Urgent production fix |
| `perf` | Faster or smaller code with unchanged behavior |
| `refactor` | Code restructuring with unchanged behavior |
| `docs` | Documentation only |
| `test` | Tests only |
| `ci` | CI configuration and scripts |
| `chore` | Upkeep, such as dependency updates |
| `release` | Release preparation |

Choose types by what users observe. Bug fixes that require refactoring use `fix`.

## Naming

- Use lowercase ASCII letters, digits, hyphens, and one forward slash.
- Separate words with hyphens, not underscores or spaces.
- Limit branch names to 50 characters.
- Describe changes in concrete words so readers scanning `git branch` understand them.
- Omit personal names, dates, and filler such as "wip", "temp", "misc", "test", and "update".
- Do not use leading, trailing, or consecutive hyphens or slashes.

## Lifecycle

- Create branches from the up-to-date default branch, usually `main`.
- Scope branches to one pull request and keep them short-lived.
- Do not commit directly to protected branches such as `main` or `release/*`.
- Delete local and remote branches after merging.
- Do not force-push shared branches. Use `git push --force-with-lease` after rebasing unshared branches.

## Before and after

```text
Bad:  fix-stuff
Good: fix/keep-last-partial-list

Bad:  alice/Add_Retry_Decorator
Good: feat/add-retry-decorator

Bad:  wip-ci-python-315
Good: ci/python-315-matrix

Bad:  feature/123_Fix-Timeout
Good: fix/123-client-timeout

Bad:  misc-cleanups
Good: refactor/parse-headers

Bad:  update-deps
Good: chore/bump-httpx
```

## Checking

```bash
git check-ref-format --branch "feat/add-retry-decorator"
```