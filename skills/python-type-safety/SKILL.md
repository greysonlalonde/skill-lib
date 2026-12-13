---
name: python-type-safety
description: Static typing for Python, from everyday annotations to library-grade APIs. Covers PEP 695 generics, Protocols, ParamSpec and Concatenate for signature-preserving decorators, @overload, TypeIs and TypeGuard narrowing, TypedDict and Unpack for typed **kwargs, discriminated unions with exhaustiveness checks, variance, Self, type tests with assert_type, ty suppressions, and .pyi stubs for native PyO3 and maturin modules. Use when adding or reviewing type annotations, designing public Python APIs, typing decorators or higher-order helpers, defining structural interfaces, fixing type checker errors, or writing stubs.
---

# Python type safety

Treat public type annotations as part of the library API. Preserve full caller type information across public signatures and keep `Any` out of public parameters and return types.

## Target Python version

Check `requires-python` in `pyproject.toml` before writing annotations.

| Feature | Native in | Before native support |
|---|---|---|
| `X \| Y` unions, `ParamSpec`, `Concatenate`, `TypeGuard`, `TypeAlias` | 3.10 | `typing_extensions` |
| `Self`, `TypeVarTuple`, `Unpack` including `**kwargs: Unpack[TD]`, `Never`, `assert_never`, `assert_type`, `LiteralString`, `Required`, `NotRequired` | 3.11 | `typing_extensions` |
| PEP 695 syntax: `def f[T]`, `class C[T]`, `type X = ...` | 3.12 | Module-level `TypeVar` and `ParamSpec`; syntax cannot be backported |
| `@override`, `TypeAliasType` | 3.12 | `typing_extensions` |
| `TypeIs`, `ReadOnly` TypedDict items, `TypeVar` defaults | 3.13 | `typing_extensions` |
| Lazy annotations from PEP 649 and PEP 749, `annotationlib` | 3.14 | Quote forward references |
| PEP 728 TypedDict `closed` and `extra_items`, PEP 747 `TypeForm`, PEP 800 `@disjoint_base`, PEP 661 builtin `sentinel` | 3.15 | `typing_extensions` 4.16+ |

Supported Python releases are 3.11+. On a 3.11 floor, write module-level `TypeVar` declarations and import newer symbols from `typing_extensions` as a runtime dependency. Examples use Python 3.12+ syntax unless marked with a later version.

## Principles for public APIs

1. **Accept abstract types and return concrete types.** Annotate parameters with `Iterable`, `Sequence`, `Mapping`, and `Callable`, and return `list`, `dict`, or `tuple`. Read-only abstract types are covariant, so `Sequence[Sub]` satisfies `Sequence[Base]`, whereas `list[Sub]` does not satisfy `list[Base]`.
2. **Exclude `Any` from public signatures.** Use a type parameter when a type flows through, or `object` when functions accept arbitrary values without assumptions.
3. **Preserve signatures in decorators.** Use `ParamSpec` so wrapped functions keep their parameter and return types. Typing a decorator with `Callable[..., Any]` erases caller types.
4. **Use overloads instead of union return types** when argument types or literal values determine the result type. Returning `str | None` forces callers to narrow unconditionally.
5. **Ship a PEP 561 `py.typed` marker** inside the package directory so type checkers read annotations from installed wheels.
6. **Test types alongside behavior.** Assert inferred types with `assert_type` and verify rejected calls with rule-specific ignore comments in CI.

## Common mistakes

| Mistake | Fix |
|---|---|
| `Callable[..., Any]` on a decorator | Use `ParamSpec`: `Callable[P, R]` |
| `def f(xs: list[Base])` | Accept `Sequence[Base]` or `Iterable[Base]` |
| `-> Any` for a complex return type | Use overloads, a generic, or `object` |
| Repeated `isinstance` checks across modules | Extract a `TypeIs` helper |
| `**kwargs: Any` | Use `**kwargs: Unpack[SomeTypedDict]` |
| `cast(...)` to silence checker errors | Fix the signature, or comment why the cast is sound |
| Expecting a frozen generic dataclass to be covariant | On Python 3.13+ dataclasses are invariant; use a class with read-only properties |
| `Any` when meaning an arbitrary value | Use `object` |
| Bare or mypy-style `# type: ignore` | Use `# ty: ignore[rule]` with the exact rule name |

## References

Read the reference file matching the task.

| Topic | File |
|---|---|
| PEP 695 generics, variance, Python 3.11 syntax, defaults, `TypeVarTuple`, `type[T]`, `TypeForm` | [references/generics.md](references/generics.md) |
| `ParamSpec`, decorator factories, `Concatenate`, sync and async decorators, async helpers | [references/decorators.md](references/decorators.md) |
| Structural interfaces, callback protocols, design rules, standard protocols, factories | [references/protocols.md](references/protocols.md) |
| `@overload`, `TypeIs` vs `TypeGuard`, `Self`, `@override` | [references/signatures-and-narrowing.md](references/signatures-and-narrowing.md) |
| `NewType`, discriminated unions, `Literal`, enums, `TypedDict` options and `Unpack`, sentinels, `Annotated`, `dataclass_transform` | [references/data-modeling.md](references/data-modeling.md) |
| `@deprecated` for functions, overloads, renamed parameters, classes, aliases, and tests | [references/deprecation.md](references/deprecation.md) |
| `object` vs `Any`, `cast`, `TYPE_CHECKING`, `Never`, `Final`, `ClassVar`, `@final`, `assert_type`, `# ty: ignore`, edge cases | [references/strictness.md](references/strictness.md) |
| `.pyi` stubs and `stubtest` verification for PyO3 and maturin extensions | [references/native-stubs.md](references/native-stubs.md) |
