# Security

Prevent command injection, SQL injection, unsafe deserialization, weak cryptography, leaked secrets, disabled TLS verification, and path traversal.

## Shell injection

```python
import subprocess
import sys


def echo_bad(text: str) -> str:
    command = f"{sys.executable} -c \"print('{text}')\""
    return subprocess.run(command, shell=True, capture_output=True, text=True, check=True).stdout


def echo(text: str) -> str:
    command = [sys.executable, "-c", "import sys; print(sys.argv[1])", text]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


attack = "'); print('injected"
assert "injected" in echo_bad(attack).splitlines()
assert echo(attack).strip() == attack
```

- Pass command arguments as a list with `shell=False` so untrusted text reaches the executable as a literal argument.
- Avoid `os.system` and `os.popen`, which invoke a shell.
- Pass `check=True` so non-zero exit codes raise instead of failing silently.
- When shell execution is unavoidable, escape values with `shlex.quote`.

## SQL injection

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE users (name TEXT, role TEXT)")
db.executemany("INSERT INTO users VALUES (?, ?)", [("ada", "admin"), ("bob", "user")])


def find_bad(name: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = db.execute(
        f"SELECT name, role FROM users WHERE name = '{name}'"
    ).fetchall()
    return rows


def find(name: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = db.execute(
        "SELECT name, role FROM users WHERE name = ?", (name,)
    ).fetchall()
    return rows


attack = "x' OR '1'='1"
assert len(find_bad(attack)) == 2
assert find(attack) == []
assert find("ada") == [("ada", "admin")]
```

- Bind values through driver parameters rather than formatting strings: `?` for `sqlite3`, `%s` for `psycopg`, and `:name` in SQLAlchemy `text()`.
- Table and column names cannot be bound as parameters; validate them against a fixed allowlist.

## Unsafe deserialization and `eval`

```python
import ast
import json

import yaml

text = "!!python/object/apply:os.getcwd []"
assert isinstance(yaml.load(text, Loader=yaml.UnsafeLoader), str)

try:
    yaml.safe_load(text)
except yaml.YAMLError as error:
    assert "could not determine a constructor" in str(error)

assert json.loads('{"retries": 3}') == {"retries": 3}
assert ast.literal_eval("[1, 2, 3]") == [1, 2, 3]
```

- Never pass untrusted data to `pickle.loads`, `yaml.load` with unsafe loaders, `eval`, or `exec`, which execute arbitrary code.
- Parse external input with `json`, `yaml.safe_load`, or `tomllib`.
- `ast.literal_eval` parses Python literals without executing code, though hostile input can cause high memory use.
- Restrict `pickle` to trusted data produced and stored inside a protected boundary.

## Weak randomness and hashes

```python
import hashlib
import hmac
import random
import secrets

random.seed(7)
first = random.randint(0, 10**9)
random.seed(7)
assert random.randint(0, 10**9) == first

token = secrets.token_urlsafe(32)
assert len(token) >= 43
assert token != secrets.token_urlsafe(32)

signature = hmac.new(b"key", b"message", hashlib.sha256).hexdigest()
assert hmac.compare_digest(signature, hmac.new(b"key", b"message", hashlib.sha256).hexdigest())
```

- Use `secrets` rather than `random` for tokens, passwords, and reset links because `random` is predictable.
- Compare secrets with `hmac.compare_digest` instead of `==` to avoid timing side channels.
- Use SHA-256 instead of MD5 or SHA-1 for security digests.
- Hash passwords with slow algorithms such as `argon2-cffi`, `bcrypt`, or `hashlib.scrypt` rather than plain SHA-256.

## Secrets in source

```python
import os

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_prefix="APP_")

    db_host: str = "localhost"
    api_key: SecretStr


os.environ["APP_API_KEY"] = "from-the-environment"
settings = Settings()

assert settings.db_host == "localhost"
assert settings.api_key.get_secret_value() == "from-the-environment"
assert "from-the-environment" not in repr(settings)
```

- Load credentials from environment variables or a secret store; secrets committed to git remain in history after deletion.
- Wrap secret fields in `SecretStr` so they stay out of `repr` and logs, and let `pydantic-settings` fail fast at startup on missing values.
- Keep `.env` ignored in git and commit a valueless `.env.example`. Rotate any committed secret immediately.

## TLS verification and HTTP timeouts

- Set explicit timeouts on sync HTTP requests: `requests` has no default timeout and can hang indefinitely, whereas `httpx` defaults to 5 seconds.
- Never disable certificate checks with `verify=False`. Pass a private certificate authority bundle path such as `verify="/path/to/ca.pem"` instead.

## Path traversal and temporary files

```python
import tempfile
from pathlib import Path


def read_upload_bad(root: Path, name: str) -> str:
    return (root / name).read_text(encoding="utf-8")


def read_upload(root: Path, name: str) -> str:
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise PermissionError(f"path escapes upload directory: {name!r}")
    return path.read_text(encoding="utf-8")


with tempfile.TemporaryDirectory() as tmpdir:
    base = Path(tmpdir)
    uploads = base / "uploads"
    uploads.mkdir()
    (uploads / "note.txt").write_text("public", encoding="utf-8")
    (base / "secret.txt").write_text("private", encoding="utf-8")

    assert read_upload_bad(uploads, "../secret.txt") == "private"
    assert read_upload(uploads, "note.txt") == "public"
    try:
        read_upload(uploads, "../secret.txt")
    except PermissionError as error:
        assert "escapes" in str(error)
```

- Resolve user-supplied paths and verify containment with `path.is_relative_to(root.resolve())`.
- Joining an absolute path such as `root / "/etc/passwd"` discards `root` entirely.
- Create temporary files with `tempfile.NamedTemporaryFile` or `TemporaryDirectory` instead of `tempfile.mktemp`, which introduces a race condition.
