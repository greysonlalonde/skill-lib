# Database tests

Isolate SQLAlchemy 2.1 tests by wrapping tests in outer transactions that roll back on teardown.

## Choosing a database engine

Test against the production database engine whenever possible. SQLite accepts SQL that PostgreSQL rejects, rejects SQL that PostgreSQL accepts, and lacks types such as `JSONB` and arrays. Reserve in-memory SQLite for portable queries.

For PostgreSQL, start one container per session with `testcontainers` or target a CI service container, create tables once, and isolate tests with transactions.

## One transaction per test

Create the engine and schema once per session, bind a per-test `Session` to an outer transaction with `join_transaction_mode="create_savepoint"`, and roll back the outer transaction on teardown so tested `commit()` calls only release savepoints.

```python
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Base class for ORM models."""


class User(Base):
    """User table row."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True)


def register(session: Session, email: str) -> User:
    """Store a new user and commit."""
    user = User(email=email)
    session.add(user)
    session.commit()
    return user


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Create schema once in an in-memory SQLite engine."""
    created = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"autocommit": False},
    )
    Base.metadata.create_all(created)
    yield created
    created.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Yield a session rolled back after test completion."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as active:
            yield active
        transaction.rollback()


def test_register_stores_user(session: Session) -> None:
    user = register(session, "ada@example.test")

    assert session.scalars(select(User.email)).all() == ["ada@example.test"]
    assert user.id is not None


def test_table_is_empty_again(session: Session) -> None:
    assert session.scalars(select(User)).all() == []
```

- Pass `connect_args={"autocommit": False}` on SQLite so the driver opens real transactions instead of leaking rows across tests; PostgreSQL does not need this option.
- Prefer transaction rollback over dropping and recreating tables per test.
- Use `select()` with `session.scalars()` instead of legacy `session.query()`.

## Constraint errors

Call `session.rollback()` after an expected `IntegrityError` because SQLAlchemy marks the session unusable until rolled back.

```python
from collections.abc import Iterator

import pytest
from sqlalchemy import String, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    """Base class for ORM models."""


class Account(Base):
    """Account table row."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True)


@pytest.fixture
def session() -> Iterator[Session]:
    """Yield a session on a fresh in-memory database."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as active:
        yield active
    engine.dispose()


def test_duplicate_email_is_rejected(session: Session) -> None:
    session.add(Account(email="ada@example.test"))
    session.commit()
    session.add(Account(email="ada@example.test"))

    with pytest.raises(IntegrityError, match="UNIQUE constraint failed"):
        session.commit()

    session.rollback()
```

## Test data

- Construct rows inline or via factory fixtures with defaults so relevant fields stay visible.
- Avoid monolithic shared seed files whose edits break unrelated tests.
- Use `polyfactory` to generate dataclass, Pydantic, and SQLAlchemy model instances from type annotations.
- Never target shared or production databases; read test URLs from a dedicated test-only setting and fail when unset.

## Parallel runs

Under `pytest-xdist`, separate worker processes share one database unless tests stay strictly inside rolled-back transactions. Give workers isolated databases via the `worker_id` fixture, which yields `gw0`, `gw1`, or `master` under `-n 0`, when tests perform real commits:

```python
import pytest


@pytest.fixture(scope="session")
def database_name(worker_id: str) -> str:
    """Return a database name unique to the xdist worker."""
    return f"test_{worker_id}"


def test_database_name_has_prefix(database_name: str) -> None:
    assert database_name.startswith("test_")
```
