# I/O and databases

Eliminate database round trips, full table scans, connection churn, and unbuffered file I/O.

## Batch writes in one transaction

```python
import sqlite3
import tempfile
import time
from pathlib import Path


def insert_one_by_one(connection: sqlite3.Connection, count: int) -> float:
    start = time.perf_counter()
    for number in range(count):
        connection.execute("INSERT INTO users (name) VALUES (?)", (f"user{number}",))
        connection.commit()
    return time.perf_counter() - start


def insert_batch(connection: sqlite3.Connection, count: int) -> float:
    start = time.perf_counter()
    rows = [(f"user{number}",) for number in range(count)]
    with connection:
        connection.executemany("INSERT INTO users (name) VALUES (?)", rows)
    return time.perf_counter() - start


with tempfile.TemporaryDirectory() as directory:
    times = []
    for insert in (insert_one_by_one, insert_batch):
        connection = sqlite3.connect(Path(directory) / f"{insert.__name__}.db")
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
        times.append(insert(connection, 300))
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone() == (300,)
        connection.close()

assert times[0] > 3 * times[1]
```

- Batch writes inside `with connection:` so disk sync occurs once per batch instead of once per row.
- Chunk massive loads into transactions of several thousand rows to avoid holding long locks.
- Use database bulk primitives such as PostgreSQL `COPY` or multi-row `INSERT` for server databases.

## Eliminate N+1 queries

Avoid querying inside loops over prior query results, where 100 parent rows trigger 101 round trips.

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total REAL)")
db.executemany("INSERT INTO users VALUES (?, ?)", [(n, f"user{n}") for n in range(100)])
db.executemany(
    "INSERT INTO orders (user_id, total) VALUES (?, ?)", [(n % 100, 10.0) for n in range(500)]
)

queries = 0
db.set_trace_callback(lambda statement: globals().__setitem__("queries", queries + 1))


def totals_slow() -> dict[str, float]:
    result: dict[str, float] = {}
    for user_id, name in db.execute("SELECT id, name FROM users").fetchall():
        row = db.execute("SELECT SUM(total) FROM orders WHERE user_id = ?", (user_id,)).fetchone()
        result[name] = row[0]
    return result


def totals() -> dict[str, float]:
    rows = db.execute(
        "SELECT users.name, SUM(orders.total) FROM users "
        "JOIN orders ON orders.user_id = users.id GROUP BY users.id"
    )
    result: dict[str, float] = dict(rows.fetchall())
    return result


slow = totals_slow()
slow_queries = queries
queries = 0
fast = totals()

assert slow == fast
assert slow_queries == 101
assert queries == 1
```

- Replace per-row queries with `JOIN` or a single batched `WHERE id IN (...)` query.
- In SQLAlchemy, eager-load relationships with `selectinload` or `joinedload` so attribute access in loops does not emit hidden queries.
- Monitor query counts per request in tests or logs to catch regressions that scale with row count.

## Indexes and query plans

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")

query = "EXPLAIN QUERY PLAN SELECT id, name FROM users WHERE email = ?"

before = db.execute(query, ("a@example.com",)).fetchall()[0][-1]
db.execute("CREATE INDEX idx_users_email ON users (email)")
after = db.execute(query, ("a@example.com",)).fetchall()[0][-1]

assert before == "SCAN users"
assert after == "SEARCH users USING INDEX idx_users_email (email=?)"
```

- Inspect query plans with `EXPLAIN QUERY PLAN` in SQLite and `EXPLAIN ANALYZE` in PostgreSQL before adding indexes.
- Index columns filtered in `WHERE`, `JOIN`, and `ORDER BY` for measured slow queries; avoid indexing unused columns because indexes add write and storage overhead.
- Avoid wrapping indexed columns in functions such as `WHERE lower(email) = ?`, which bypasses plain indexes.

## Fetch less data

- Select required columns rather than `SELECT *`, and push filtering, sorting, and aggregation into SQL.
- Paginate with keyset filters such as `WHERE id > ? ORDER BY id LIMIT 100` instead of large `OFFSET` clauses that scan skipped rows.
- Iterate over cursors or call `fetchmany(1000)` on large result sets instead of `fetchall()`.

## Reuse connections

- Reuse long-lived connections through pools such as `psycopg_pool`, SQLAlchemy engines, or shared `httpx.Client` instances to avoid repeated TCP, TLS, and auth handshakes.
- Budget pool sizes across service replicas so total connections stay within database limits, and set connect and query timeouts.

## File I/O and serialization

```python
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "events.log"
    path.write_text("".join(f"event {n}\n" for n in range(10_000)), encoding="utf-8")

    with path.open(encoding="utf-8") as handle:
        count = sum(1 for line in handle if line.endswith("9\n"))

assert count == 1000
```

- Iterate directly over text file handles to stream line by line, and read binary streams in 1 MiB chunks via `while chunk := handle.read(1 << 20):`.
- Batch small writes with `writelines` or `join`, avoiding per-line `write` and `flush` syscalls.
- Use `orjson` for hot JSON serialization, which measured 5x faster at writing and ~2x faster at reading than `json`, and use Parquet for large tabular datasets.
- Compress payloads only when network transfer outweighs CPU compression cost.
