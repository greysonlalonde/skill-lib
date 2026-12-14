---
name: git-conventions
description: Git conventions for branches, commit messages, and pull request titles. Covers branch naming and lifecycle, Conventional Commits 1.0.0 types and version bumps, scopes, breaking changes, lowercase subjects of at most 72 characters, imperative mood, bodies, footers, and checking messages with commitizen. Use whenever creating or naming a branch, writing, editing, or reviewing a commit message or pull request title, or choosing a commit type.
---

# Git conventions

Apply these conventions unless a repository documents its own.

## Rules

- Name branches `<type>/<description>` in lowercase kebab-case with no personal names or filler.
- Branch from the default branch, scope branches to one pull request, and delete them after merging.
- Format commit messages with Conventional Commits 1.0.0: `<type>(<scope>): <description>`.
- Choose types by what users observe. Bug fixes that require refactoring are `fix`.
- Write lowercase imperative subjects of at most 72 characters with no trailing periods.
- Name changed items, such as functions, commands, or settings, in subjects.
- Keep commits focused on one logical change.
- Format pull request titles like commit subjects.
- Do not add trailers crediting tools or assistants.

## References

Read the file for the task at hand.

| Task | File |
|---|---|
| Commit message or pull request title | [references/commits.md](references/commits.md) |
| Branch naming and lifecycle | [references/branches.md](references/branches.md) |