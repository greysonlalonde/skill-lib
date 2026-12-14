---
name: docs-writing
description: Writing rules and format references for documentation in any language. Covers docstrings, doc comments, READMEs, guides, and CHANGELOGs, with format references for Python strict Google style, Rust rustdoc, TypeScript TSDoc, JavaScript JSDoc, Go doc comments, and README and CHANGELOG structure. Enforces plain-language minimalist prose, direct imperative instructions, active voice, established technical terminology, complete sentences, zero parentheses in prose, no pragmatic adverbs or filler quantifiers, no internal references, and no implementation details in user documents. Use whenever writing, editing, or reviewing docstrings, doc comments, READMEs, guides, or CHANGELOGs.
---

# Docs writing

Apply these rules to docstrings, doc comments, READMEs, guides, and CHANGELOGs in any language.

## Rules

**Language**

- Write plain-language minimalist prose: prefer generic plurals for categories, define terms once, and omit pleonasms.
- Write concise, natural, technically precise prose in complete sentences with parallel list items.
- Use direct imperative mood for rules and instructions. Avoid inanimate agency, such as "titles follow rules".
- Prefer active voice and direct phrasing.
- Prefer established technical terminology over colloquialisms and metaphors: write "the function returns", not "the function hands back".
- Achieve brevity through precise word choice, not grammatical compression. Keep subjects and verbs in prose, and use article elision only in short summaries and labels.
- Omit pragmatic adverbs such as "already", "still", "too", "just", and "simply", along with circumlocution, redundancy, and unnecessary qualifiers.

**Content**

- State facts outright. Do not leave readers to infer missing information.
- Do not use "every", "all", "each", or similar quantifiers as filler. "One version across registries" covers the registries without a quantifier; use one only to stress that nothing was skipped.
- Connect sentences directly to preceding ones. Cut follow-on details readers do not need.
- Do not use parentheses in prose, headings, or code comments. State the point in the sentence or remove it, reserving parentheses for code syntax.
- Do not reference chats, private conversations, internal findings, or private systems outside the codebase unless strictly warranted.

**Documents only.** Do not expose implementation details in READMEs, guides, or CHANGELOGs. Describe what users can do and what they get, not internal mechanics. This restriction does not apply to doc comments.

**Format conventions take precedence.** Use a format's conventional form when it defines one. Short summaries such as "Get user by ID." may omit subjects and articles by convention while body prose keeps complete sentences.

## Before and after

Docstring:

```python
# Bad: filler, qualifiers, an aside, an internal reference
def get_user(user_id: UserId) -> User | None:
    """This function is basically used to fetch the user from the database.

    Note that this can be somewhat slow, as we found in the perf
    investigation, so you might want to cache it.
    """

# Bad: grammatical compression
def get_user(user_id: UserId) -> User | None:
    """Fetch by ID. `None` if missing."""

# Good
def get_user(user_id: UserId) -> User | None:
    """Return user by ID, or `None` if no matching user exists."""
```

Doc paragraph:

```markdown
<!-- Bad: implementation details, an internal reference, an aside -->
Under the hood, sessions are stored in a CRDT-backed SQLite file with a
custom LRU cache, which the team chose after the March outage. Fun fact:
this also makes tests faster.

<!-- Bad: a metaphor and a colloquialism -->
Sessions live on disk, so a restart won't blow them away.

<!-- Good -->
The application saves sessions to disk. Sessions persist across restarts.
```

## References

Keep standard documentation formats for the language in use and apply these wording rules inside them. Read the file for the task at hand.

| Task | File |
|---|---|
| Python docstrings | [references/python.md](references/python.md) |
| Rust doc comments | [references/rust.md](references/rust.md) |
| READMEs or CHANGELOGs | [references/project-docs.md](references/project-docs.md) |

## Review checklist

Verify these points before finishing documents or doc comments:

1. Are body sentences complete, with subjects and verbs, limiting article elision to short summaries?
2. Are terms established technical terminology, with no metaphors or colloquialisms?
3. Can any word, pleonasm, pragmatic adverb, filler quantifier, or sentence be cut without losing meaning?
4. Are instructions in direct imperative and prose in active voice, with no inanimate agency?
5. Are prose, headings, and code comments free of parentheses?
6. Do sentences connect directly without leaving facts for readers to infer?
7. Is the text free of chat references, internal findings, and private systems?
8. Do user-facing documents omit unnecessary implementation details?
