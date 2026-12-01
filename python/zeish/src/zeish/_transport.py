"""Wire layer: generated Connect clients for both planes, plus the retry/translate helper.

The control plane is Connect (HTTP/1.1 or 2) at ``{api_url}/rpc``. The data plane is
gRPC over HTTP/2 to sandboxd (tonic) through proxyd. connect-python speaks both, so one
generated stub set and one HTTP stack serve the whole SDK.

``Backend`` is the seam the conformance fake plugs into; nothing above this module
imports generated client classes.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypeVar
from urllib.parse import urlsplit

from connectrpc.code import Code
from connectrpc.errors import ConnectError
from connectrpc.protocol import ProtocolType
from pyqwest import Client as HTTPClient
from pyqwest import HTTPTransport, HTTPVersion

from zeish._config import ClientOptions
from zeish._errors import translate
from zeish.cloud.control.v1.internet_policy_connect import InternetPoliciesServiceClient
from zeish.cloud.control.v1.templates_connect import TemplateServiceClient
from zeish.sandbox.control.v1.control_connect import SandboxControlServiceClient
from zeish.sandbox.data.v1.data_connect import SandboxDataServiceClient
from zeish.sandbox.exec.v1.exec_connect import ExecServiceClient

T = TypeVar("T")

_RETRYABLE = {Code.UNAVAILABLE, Code.RESOURCE_EXHAUSTED, Code.DEADLINE_EXCEEDED}


class DataPlane(Protocol):
    exec: Any  # ExecServiceClient-shaped
    data: Any  # SandboxDataServiceClient-shaped


class Backend(Protocol):
    control: Any  # SandboxControlServiceClient-shaped
    templates: Any
    policies: Any

    def data_plane(self, sandbox_rpc_url: str) -> DataPlane: ...

    async def aclose(self) -> None: ...


class _DataPlane:
    def __init__(self, exec_client: Any, data_client: Any) -> None:
        self.exec = exec_client
        self.data = data_client


class ConnectBackend:
    """Real backend over connect-python + pyqwest."""

    def __init__(self, options: ClientOptions) -> None:
        self._options = options
        control_http = HTTPClient(HTTPTransport(tls_include_system_certs=True))
        self._http = [control_http]
        base = f"{options.api_url}/rpc"
        common: dict[str, Any] = {"send_compression": None, "http_client": control_http}
        self.control = SandboxControlServiceClient(base, **common)
        self.templates = TemplateServiceClient(base, **common)
        self.policies = InternetPoliciesServiceClient(base, **common)
        self._planes: dict[str, _DataPlane] = {}

    def data_plane(self, sandbox_rpc_url: str) -> DataPlane:
        plane = self._planes.get(sandbox_rpc_url)
        if plane is None:
            plaintext = urlsplit(sandbox_rpc_url).scheme == "http"
            http = HTTPClient(
                HTTPTransport(
                    tls_include_system_certs=True,
                    tls_ca_cert=self._options.sandbox_rpc_ca,
                    # gRPC needs HTTP/2: prior knowledge for h2c, ALPN for TLS.
                    http_version=HTTPVersion.HTTP2 if plaintext else None,
                    tcp_keepalive_interval=15.0,
                )
            )
            self._http.append(http)
            # tonic doesn't accept compressed requests unless configured to.
            kw: dict[str, Any] = {
                "protocol": ProtocolType.GRPC,
                "send_compression": None,
                "http_client": http,
            }
            plane = _DataPlane(
                ExecServiceClient(sandbox_rpc_url, **kw),
                SandboxDataServiceClient(sandbox_rpc_url, **kw),
            )
            self._planes[sandbox_rpc_url] = plane
        return plane

    async def aclose(self) -> None:
        for plane in self._planes.values():
            await plane.exec.close()
            await plane.data.close()
        for client in (self.control, self.templates, self.policies):
            await client.close()
        self._planes.clear()


async def call(
    fn: Callable[[], Awaitable[T]],
    options: ClientOptions,
    *,
    idempotent: bool,
    context: str,
) -> T:
    """Run one unary call with the SDK retry policy; raise translated errors.

    Only idempotent calls (reads, and mutations that carry an idempotency key) are
    retried: a lost response to a non-idempotent mutation could otherwise run it twice.
    """
    policy = options.retry
    attempt = 0
    while True:
        try:
            return await fn()
        except ConnectError as err:
            attempt += 1
            if not idempotent or err.code not in _RETRYABLE or attempt >= policy.attempts:
                raise translate(err, context) from err
            await asyncio.sleep(backoff(attempt, options))


def backoff(attempt: int, options: ClientOptions) -> float:
    cap = min(options.retry.max_backoff, options.retry.initial_backoff * (2 ** (attempt - 1)))
    return random.uniform(cap / 2, cap)
