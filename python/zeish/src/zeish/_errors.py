"""Exceptions raised by the SDK. Wire errors are translated once, here."""

from __future__ import annotations

import asyncio

from connectrpc.errors import ConnectError

from zeish._spec import ERROR_KINDS


class ZeishError(Exception):
    """Base class for every SDK error. ``code`` is the Connect/gRPC code name."""

    def __init__(self, message: str, *, code: str = "unknown") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class AuthError(ZeishError):
    """The API key or data-plane token was missing, invalid or not permitted."""


class NotFoundError(ZeishError):
    """The sandbox, snapshot, template or path does not exist."""


class PathNotFoundError(NotFoundError, FileNotFoundError):
    """A remote path (file or directory inside a sandbox) does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="not_found")


class InvalidRequestError(ZeishError):
    """The server rejected the request's arguments or the resource's state."""


class RateLimitedError(ZeishError):
    """The organization hit a rate, concurrency or quota limit."""


class UnavailableError(ZeishError):
    """A transient failure that survived every retry."""


class NotSupportedError(ZeishError):
    """The feature needs a server API that this region doesn't serve yet."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="unimplemented")


class ReadyTimeoutError(ZeishError, TimeoutError):
    """The sandbox didn't become usable within ``ready_timeout``."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="deadline_exceeded")


_BY_KIND: dict[str, type[ZeishError]] = {
    "auth": AuthError,
    "invalid_request": InvalidRequestError,
    "not_found": NotFoundError,
    "not_supported": NotSupportedError,
    "rate_limited": RateLimitedError,
    "unavailable": UnavailableError,
}


def translate(err: ConnectError, context: str = "") -> ZeishError:
    """Map a Connect/gRPC error to the SDK's exception hierarchy."""
    # connectrpc reports a cancelled task as an error, which would hide the cancellation
    # from ``asyncio.timeout`` and task groups.
    if isinstance(err.__cause__, asyncio.CancelledError):
        raise err.__cause__
    kind = ERROR_KINDS.get(err.code.value)
    cls = _BY_KIND[kind] if kind else ZeishError
    message = f"{context}: {err.message}" if context else err.message
    if cls is NotSupportedError:
        return NotSupportedError(message)
    out = cls(message, code=err.code.value)
    out.__cause__ = err
    return out
