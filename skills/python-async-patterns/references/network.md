# HTTP, sockets, and subprocesses

Build async HTTP clients, TCP streams, and subprocess runners. The HTTP examples use `httpx` 0.29 without network access.

## One client for many requests

```python
import asyncio

import httpx


def fake_api(request: httpx.Request) -> httpx.Response:
    """Handle mock API requests."""
    return httpx.Response(200, json={"path": request.url.path})


async def fetch_paths(client: httpx.AsyncClient, paths: list[str]) -> list[str]:
    """Fetch paths with one shared client."""
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(client.get(path)) for path in paths]
    return [task.result().raise_for_status().json()["path"] for task in tasks]


async def main() -> list[str]:
    async with httpx.AsyncClient(
        base_url="https://api.example.com",
        timeout=httpx.Timeout(10.0, connect=5.0),
        limits=httpx.Limits(max_connections=20),
        transport=httpx.MockTransport(fake_api),
    ) as client:
        return await fetch_paths(client, ["/a", "/b"])


assert asyncio.run(main()) == ["/a", "/b"]
```

- **Create one client and reuse it.** Clients hold connection pools; creating a client per request opens new connections repeatedly.
- Close clients with `async with`, or call `await client.aclose()` at shutdown.
- Set explicit timeouts. `httpx` defaults to 5 seconds, while `aiohttp` defaults to 5 minutes total.
- Call `raise_for_status()` because 500 responses do not raise exceptions by default.
- Remove `transport=` to contact a real server. Use `MockTransport` to test client code without network access.
- `requests` is synchronous and blocks the event loop. Use `httpx` or `aiohttp` in async code.

## Bounded concurrent requests

```python
import asyncio

import httpx


def fake_api(request: httpx.Request) -> httpx.Response:
    """Return a 500 error for `/bad` and 200 otherwise."""
    if request.url.path == "/bad":
        return httpx.Response(500)
    return httpx.Response(200, text=request.url.path)


async def fetch(client: httpx.AsyncClient, limit: asyncio.Semaphore, path: str) -> str | None:
    """Fetch one path and return `None` on HTTP failure."""
    async with limit:
        try:
            response = await client.get(path)
            response.raise_for_status()
        except httpx.HTTPError:
            return None
        return response.text


async def main() -> list[str | None]:
    limit = asyncio.Semaphore(5)
    transport = httpx.MockTransport(fake_api)
    async with httpx.AsyncClient(base_url="https://api.example.com", transport=transport) as client:
        return await asyncio.gather(*(fetch(client, limit, p) for p in ["/a", "/bad", "/c"]))


assert asyncio.run(main()) == ["/a", None, "/c"]
```

- Catch the library error type, `httpx.HTTPError`. Broad `except Exception` handlers hide bugs.
- Retry only transient errors: timeouts, connection errors, 429, and 5xx. Increase delay between attempts and cap retries.
- Connection pool limits and semaphores both bound open connections. Semaphores bound surrounding work as well.

## Streaming responses

```python
import asyncio

import httpx


def fake_api(request: httpx.Request) -> httpx.Response:
    """Return a multi-line body."""
    return httpx.Response(200, content=b"line one\nline two\n")


async def main() -> list[str]:
    transport = httpx.MockTransport(fake_api)
    async with httpx.AsyncClient(transport=transport) as client:
        async with client.stream("GET", "https://api.example.com/log") as response:
            response.raise_for_status()
            return [line async for line in response.aiter_lines()]


assert asyncio.run(main()) == ["line one", "line two"]
```

Stream large downloads and server-sent events. `client.get` reads the full body into memory.

## aiohttp

Apply the same patterns with `aiohttp` 3.14:

```python
import asyncio

import aiohttp


async def fetch_text(session: aiohttp.ClientSession, url: str) -> str:
    """Fetch one URL as text."""
    async with session.get(url) as response:
        response.raise_for_status()
        return await response.text()


async def fetch_all(urls: list[str]) -> list[str]:
    """Fetch URLs with one shared session."""
    timeout = aiohttp.ClientTimeout(total=10)
    connector = aiohttp.TCPConnector(limit=20, limit_per_host=5)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        return await asyncio.gather(*(fetch_text(session, url) for url in urls))
```

- **Read response bodies inside `async with session.get(...)`.** Connections return to the pool when the block exits, so reading a response afterward fails.
- Calling `await session.get(url)` without `async with` leaks connections until the response closes.
- Create one `ClientSession` per program inside a coroutine.

## TCP streams

```python
import asyncio


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Echo one line in uppercase."""
    line = await reader.readline()
    writer.write(line.upper())
    await writer.drain()
    writer.close()
    await writer.wait_closed()


async def main() -> bytes:
    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with server:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"hello\n")
        await writer.drain()
        reply = await reader.readline()
        writer.close()
        await writer.wait_closed()
    return reply


assert asyncio.run(main()) == b"HELLO\n"
```

- Call `await writer.drain()` after `write` so slow peers apply backpressure instead of growing write buffers without bound.
- Close streams with `writer.close()` followed by `await writer.wait_closed()`.
- `readline`, `readexactly`, and `readuntil` return short data or raise `IncompleteReadError` when peers close early.
- Use dedicated libraries such as `websockets` or a web framework for WebSocket or HTTP servers.

## Subprocesses

```python
import asyncio
import sys


async def run(*args: str) -> tuple[int, str]:
    """Run a command and return exit code and output."""
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    output, _ = await process.communicate()
    return process.returncode or 0, output.decode().strip()


assert asyncio.run(run(sys.executable, "-c", "print('hi')")) == (0, "hi")
```

- `subprocess.run` blocks the event loop. Use `asyncio.create_subprocess_exec`.
- Pass arguments as separate strings. `create_subprocess_shell` with untrusted input allows shell injection.
- Read output with `communicate()`. Reading `stdout` and `stderr` sequentially can deadlock when pipes fill.
- On timeout, call `process.kill()` followed by `await process.wait()` so child processes terminate.
