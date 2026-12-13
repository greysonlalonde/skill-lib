---
name: python-anti-patterns
description: Common Python anti-patterns covering runtime traps, naming mistakes, error handling, logging, resource leaks, security vulnerabilities, and fragile design. Use when writing, editing, or reviewing Python code to prevent subtle bugs, swallowed exceptions, injection flaws, and hidden global state.
---

# Python anti-patterns

Avoid high-impact Python mistakes while writing code and catch them systematically during code review.

## Review priority

Check highest-impact failure modes first:

1. Security: outside input reaching shells, SQL, file paths, or deserializers.
2. Swallowed errors, lost exception causes, and missing boundary validation.
3. Unclosed resources and network calls missing timeouts or TLS verification.
4. Runtime traps and misleading names in changed lines.
5. Architecture coupling, multi-layer retries, and hidden global state.

## References

Read the reference file matching the task.

| Topic | File |
|---|---|
| Truthiness vs `None`, floats and money, UTC datetimes, mutation while iterating, UTF-8 encoding, common traps, naming anti-patterns | [references/language-traps.md](references/language-traps.md) |
| Swallowed exceptions, lost causes, `assert` validation, batch failures, boundary validation, logging, and resource leaks | [references/errors-and-resources.md](references/errors-and-resources.md) |
| Shell injection, SQL parameters, unsafe deserialization, weak randomness, leaked secrets, TLS, and path traversal | [references/security.md](references/security.md) |
| I/O inside business logic, leaking ORM rows, duplicated or stacked retries, and module-level mutable state | [references/design.md](references/design.md) |
