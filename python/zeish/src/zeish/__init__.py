"""Zeish Python SDK: microVM sandboxes for agents and RL environments.

Async-first (``AsyncZeish``) with a synchronous façade (``Zeish``) over the same core.
Generated protobuf/Connect stubs live in ``zeish.sandbox.*`` and ``zeish.cloud.*``.
"""

from zeish._client import AsyncTemplates, AsyncZeish, TemplateInfo
from zeish._config import ClientOptions, RetryPolicy
from zeish._errors import (
    AuthError,
    InvalidRequestError,
    NotFoundError,
    NotSupportedError,
    RateLimitedError,
    ReadyTimeoutError,
    UnavailableError,
    ZeishError,
)
from zeish._exec import (
    AsyncExec,
    AsyncExecution,
    ExecDefaults,
    ExecError,
    ExecEvent,
    ExecResult,
    Exited,
    Output,
    Started,
)
from zeish._files import AsyncFiles, FileInfo
from zeish._proto_ref import PROTO_REF
from zeish._sandbox import (
    AsyncSandbox,
    AsyncSandboxes,
    InternetPolicy,
    SandboxInfo,
    SnapshotInfo,
    SnapshotSource,
    TemplateSource,
)
from zeish._sync import Zeish

__version__ = "0.1.0"

__all__ = [
    "PROTO_REF",
    "AsyncExec",
    "AsyncExecution",
    "AsyncFiles",
    "AsyncSandbox",
    "AsyncSandboxes",
    "AsyncTemplates",
    "AsyncZeish",
    "AuthError",
    "ClientOptions",
    "ExecDefaults",
    "ExecError",
    "ExecEvent",
    "ExecResult",
    "Exited",
    "FileInfo",
    "InternetPolicy",
    "InvalidRequestError",
    "NotFoundError",
    "NotSupportedError",
    "Output",
    "RateLimitedError",
    "ReadyTimeoutError",
    "RetryPolicy",
    "SandboxInfo",
    "SnapshotInfo",
    "SnapshotSource",
    "Started",
    "TemplateInfo",
    "TemplateSource",
    "UnavailableError",
    "Zeish",
    "ZeishError",
]
