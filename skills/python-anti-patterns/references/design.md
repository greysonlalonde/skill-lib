# Design

Separate pure business rules from I/O, convert storage rows at boundaries, centralize retries in one layer, and avoid hidden global state.

## Business logic mixed with I/O

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE orders (user_id INTEGER, total REAL)")
db.executemany("INSERT INTO orders VALUES (?, ?)", [(1, 40.0)] * 11)


def discount_bad(user_id: int) -> float:
    rows = db.execute("SELECT total FROM orders WHERE user_id = ?", (user_id,)).fetchall()
    return 0.15 if len(rows) > 10 else 0.0


def discount(order_count: int) -> float:
    return 0.15 if order_count > 10 else 0.0


def order_count(connection: sqlite3.Connection, user_id: int) -> int:
    row = connection.execute("SELECT COUNT(*) FROM orders WHERE user_id = ?", (user_id,)).fetchone()
    return int(row[0])


assert discount_bad(1) == 0.15
assert discount(order_count(db, 1)) == 0.15
assert discount(10) == 0.0
```

- Fetch data at the edge, compute decisions in pure functions, and persist results at the edge so business rules test cleanly without a database.
- Inject connections and clients as arguments instead of reading module globals.

## Storage models in public interfaces

```python
from pydantic import BaseModel, ConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    """Base class for ORM models."""


class UserRow(Base):
    """Database row in the users table."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]
    password_hash: Mapped[str]


class UserResponse(BaseModel):
    """Public API representation of a user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


def get_user(session: Session, user_id: int) -> UserResponse | None:
    row = session.get(UserRow, user_id)
    return None if row is None else UserResponse.model_validate(row)


engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
with Session(engine) as session:
    session.add(UserRow(id=1, email="ada@example.com", password_hash="x"))
    session.commit()
    user = get_user(session, 1)

assert user is not None
assert user.model_dump() == {"id": 1, "email": "ada@example.com"}
```

- Returning ORM rows leaks internal columns such as `password_hash` and couples API contracts to table schemas.
- Convert rows at the boundary with `Model.model_validate(row)` and `from_attributes=True` instead of deprecated Pydantic v1 `from_orm`.
- Look up primary keys with SQLAlchemy 2.0 `session.get(Model, key)` rather than legacy `session.query(Model).get(key)`.
- Apply the same boundary conversion to protobuf messages and third-party client objects.

## Centralized retry policies

```python
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

calls = 0


@retry(
    retry=retry_if_exception_type(ConnectionError),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.001, max=0.01),
    reraise=True,
)
def fetch_status() -> str:
    """Fail twice, then return ok."""
    global calls
    calls += 1
    if calls < 3:
        raise ConnectionError("temporary")
    return "ok"


assert fetch_status() == "ok"
assert calls == 3
```

- Centralize retry policies in one decorator or client wrapper instead of duplicating `try`/`except`/`sleep` loops across functions.
- Add jitter with `wait_random_exponential` when many clients retry concurrently.
- Retry only idempotent operations, or attach an idempotency key for mutations such as payments.
- Pass `reraise=True` so `tenacity` raises the underlying exception rather than wrapping it in `RetryError`.

## Retries at multiple layers

Stacking 3 attempts in application code, 3 in an HTTP client, and 3 in a proxy amplifies one failing call into 27 downstream requests.

- Retry in one layer only and disable automatic retries in other layers.
- Check library defaults: `httpx` does not retry automatically, whereas `urllib3.Retry`, AWS SDKs, and service meshes do.
- Enforce one overall deadline across retries and stop once it expires.

## Hidden global state and import side effects

```python
from dataclasses import dataclass, field

cache: dict[str, int] = {}


def lookup_bad(key: str) -> int:
    if key not in cache:
        cache[key] = len(key)
    return cache[key]


@dataclass
class Lookup:
    """Lookup service owning an isolated cache."""

    cache: dict[str, int] = field(default_factory=dict)

    def get(self, key: str) -> int:
        if key not in self.cache:
            self.cache[key] = len(key)
        return self.cache[key]


lookup_bad("abc")
assert "abc" in cache

first, second = Lookup(), Lookup()
first.get("abc")
assert second.cache == {}
```

- Hold mutable state in objects passed to callers rather than module-level dicts or lists that leak across callers and tests.
- Open connections and read files inside `main` or factories rather than at import time, because import-time work runs during test discovery and tooling imports.
- Module-level immutable constants are fine; avoid both `global` statements and in-place mutation of module-level dicts or lists.
