"""Synchronous API: a generic façade that drives the async core on one background loop.

There is no second implementation. Every coroutine method becomes blocking, every async
iterator becomes a plain iterator, and returned core objects (sandboxes, executions,
the ``exec``/``files`` namespaces) are wrapped the same way, recursively.
"""

from __future__ import annotations

import asyncio
import inspect
import threading
from collections.abc import AsyncIterator, Iterator
from typing import Any

from zeish._client import AsyncZeish


class _Loop:
    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self.loop.run_forever, name="zeish-sync", daemon=True
        )
        self._thread.start()

    def run(self, coro: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result()

    def iterate(self, agen: AsyncIterator[Any]) -> Iterator[Any]:
        try:
            while True:
                try:
                    yield self.run(agen.__anext__())
                except StopAsyncIteration:
                    return
        finally:
            aclose = getattr(agen, "aclose", None)
            if aclose is not None:
                self.run(aclose())

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=5)
        self.loop.close()


def _is_core(value: Any) -> bool:
    return type(value).__module__.startswith("zeish._") and not _is_plain(value)


def _is_plain(value: Any) -> bool:
    # Dataclass results (ExecResult, SandboxInfo, ...) are returned as-is.
    return hasattr(value, "__dataclass_fields__")


class _Proxy:
    def __init__(self, target: Any, loop: _Loop) -> None:
        object.__setattr__(self, "_target", target)
        object.__setattr__(self, "_loop", loop)

    def __repr__(self) -> str:
        return repr(self._target)

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._target, name)
        if callable(attr) and not isinstance(attr, type):

            def call(*args: Any, **kwargs: Any) -> Any:
                return self._wrap(attr(*args, **kwargs))

            call.__name__ = name
            call.__doc__ = attr.__doc__
            return call
        return self._wrap(attr)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._target, name, value)

    def _wrap(self, value: Any) -> Any:
        if inspect.isawaitable(value):
            value = self._loop.run(_await(value))
        if inspect.isasyncgen(value) or (
            hasattr(value, "__anext__") and not hasattr(value, "__next__")
        ):
            return (self._wrap(v) for v in self._loop.iterate(value))
        if isinstance(value, list):
            return [self._wrap(v) for v in value]
        if _is_core(value):
            return _Proxy(value, self._loop)
        return value

    def __enter__(self) -> Any:
        aenter = getattr(self._target, "__aenter__", None)
        if aenter is not None:
            self._loop.run(aenter())
        return self

    def __iter__(self) -> Iterator[Any]:
        # Core objects that are async iterables themselves, such as a terminal's output.
        return (self._wrap(v) for v in self._loop.iterate(self._target.__aiter__()))

    def __exit__(self, *exc: object) -> None:
        aexit = getattr(self._target, "__aexit__", None)
        if aexit is not None:
            self._loop.run(aexit(*exc))


async def _await(awaitable: Any) -> Any:
    return await awaitable


class Zeish(_Proxy):
    """Synchronous Zeish client with the same API as ``AsyncZeish``.

    >>> with Zeish() as z:
    ...     with z.sandboxes.create(template="tmpl_...") as sb:
    ...         print(sb.exec.run("uname -a").stdout)
    """

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        loop = _Loop()

        async def build() -> AsyncZeish:
            return AsyncZeish(api_key, **kwargs)

        try:
            client = loop.run(build())
        except BaseException:
            loop.stop()
            raise
        super().__init__(client, loop)

    def close(self) -> None:
        try:
            self._loop.run(self._target.aclose())
        finally:
            self._loop.stop()

    def __exit__(self, *exc: object) -> None:
        self.close()
