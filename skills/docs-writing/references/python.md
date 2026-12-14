# Python docstrings and comments

Use strict Google style for Python docstrings and comments, following the [Google Python Style Guide, section 3.8](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings).

## Format

Use only these sections:

| Target | Allowed sections |
|---|---|
| Functions and methods | `Args:`, `Returns:`, `Raises:`. Generators use `Yields:` instead of `Returns:`. |
| Classes | `Attributes:` |
| Modules | No sections; an optional `Typical usage example:` paragraph is allowed. |

Do not use Napoleon extensions such as `Example:`, `Examples:`, `Note:`, `Notes:`, `Warning:`, `See Also:`, `Todo:`, `Keyword Args:`, `Other Parameters:`, and `References:`, or aliases such as `Arguments:`, `Parameters:`, and `Return:`. Place that content in the description.

- Enclose docstrings in `"""` quotes.
- Limit summaries to one line of at most 80 characters ending with `.`, `?`, or `!`. Place a blank line after summaries when docstrings continue.
- Write function and method summaries in the imperative mood: "Get user by ID.", not "Gets user by ID.".
- Omit subjects in summaries by convention, and drop articles in short summaries when clear: "Get user by ID.".
- Write descriptions and section entries as complete sentences or noun phrases in active voice with no parentheses.
- Use one-line docstrings and omit sections when names and signatures convey the rest.
- List parameters by name in `Args:`, including `*` on `*args` and `**` on `**kwargs`. Omit types when signatures are annotated.
- Describe the meaning of results in `Returns:`, not annotated types. Omit `Returns:` for functions returning `None`, or when summaries start with "Return" and describe results completely.
- Describe tuple results as single values: "A tuple of rows and total, where rows is ...". Do not list parts as separate return values.
- Describe yielded items in `Yields:`, not generators.
- List interface exceptions in `Raises:`. Omit exceptions caused only by contract violations.
- Do not repeat defaults shown in signatures.
- Indent section bodies by 4 spaces and continuation lines by 4 additional spaces.
- Describe behavior and calling contracts. Mention implementation details only when callers must know them, such as mutated arguments.
- Write docstrings for public APIs, nontrivial functions, and non-obvious logic.

## Modules

```python
"""Retry helpers for intermittent failures.

Wrap sync and async functions to retry failed calls after a delay.

Typical usage example:

  @retry(attempts=3)
  def fetch(url: str) -> bytes: ...
"""
```

## Functions

```python
def process_batch(
    items: list[Item],
    max_workers: int = 4,
    on_progress: Callable[[int, int], None] | None = None,
) -> BatchResult:
    """Process items in parallel with a worker pool.

    Run items across workers and invoke `on_progress` with completed and
    total counts after each item finishes.

    Args:
        items: Items to process.
        max_workers: Maximum concurrent items.
        on_progress: Callback invoked after each item with completed and
            total counts.

    Returns:
        Succeeded and failed items, with an exception attached to each
        failure.

    Raises:
        PoolError: If the worker pool fails to start.
    """
```

One line is sufficient when signatures convey the rest:

```python
def is_expired(token: Token) -> bool:
    """Return whether the token is past its expiry time."""
```

## Generators

```python
def chunk[T](items: Sequence[T], size: int) -> Iterator[list[T]]:
    """Split items into fixed-size lists.

    Args:
        items: Items to split.
        size: Maximum list length; must be positive.

    Yields:
        The next list of items. The final list may be shorter than `size`.
    """
```

## Decorated functions

Describe behavior after decorators apply. `@contextmanager` functions return context managers, so use `Returns:`, not `Yields:`, and annotate them as `Generator[T]` because `ty` flags `Iterator[T]` as deprecated.

```python
@contextlib.contextmanager
def open_session(url: str) -> Generator[Session]:
    """Open a session and close it when the block ends.

    Args:
        url: Server address.

    Returns:
        A context manager providing the open session.
    """
```

## Classes, properties, and `__init__`

State what an instance represents in class summaries; do not write "Class that ...". List public attributes in `Attributes:`, not properties.

```python
class UserService:
    """Service for creating, reading, updating, and deleting users.

    Attributes:
        repository: Storage for user records.
        logger: Logger for service events.
    """

    def __init__(self, repository: UserRepository, logger: Logger) -> None:
        """Initialize the service with storage and a logger."""
        self.repository = repository
        self.logger = logger

    @property
    def user_count(self) -> int:
        """Number of stored users."""
        return self.repository.count()
```

Write property docstrings like attributes: "Number of stored users.", not "Return the number of stored users.".

## Exceptions

State what the exception represents, not where it is raised.

```python
class RateLimitError(Exception):
    """Provider rejected the request because of rate limits."""
```

## Overridden methods

Omit docstrings on `@override` methods unless they change the base contract. Do not write `"""See base class."""`.

## Tests

Omit docstrings on test modules and test functions unless they state non-obvious context, such as regenerating fixtures. Disable `D` rules under `tests/`.

## Inline comments

- Explain why code exists rather than restating what it does.
- Place comments on their own line above the code, or after two spaces for short trailing comments.
- Write complete sentences starting with a capital letter and ending with a period, wrapped at 80 characters.

```python
# The provider counts a request against the limit even when it fails.
remaining -= 1
```

