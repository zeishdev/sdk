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

from connectrpc.errors import ConnectError
from connectrpc.protocol import ProtocolType
from pyqwest import Client as HTTPClient
from pyqwest import HTTPTransport, HTTPVersion

from zeish._config import ClientOptions
from zeish._errors import translate
from zeish._spec import RETRY_CODES, RETRY_KEYED, RETRY_SAFE
from zeish.cloud.control.v1.audit_connect import AuditServiceClient
from zeish.cloud.control.v1.auth_connect import AuthServiceClient
from zeish.cloud.control.v1.billing_connect import BillingServiceClient
from zeish.cloud.control.v1.files_connect import FilesServiceClient
from zeish.cloud.control.v1.internet_policy_connect import InternetPoliciesServiceClient
from zeish.cloud.control.v1.limits_connect import LimitsServiceClient
from zeish.cloud.control.v1.organizations_connect import OrganizationsServiceClient
from zeish.cloud.control.v1.programmatic_access_connect import ProgrammaticAccessServiceClient
from zeish.cloud.control.v1.resources_connect import ResourceServiceClient
from zeish.cloud.control.v1.secrets_connect import SecretsServiceClient
from zeish.cloud.control.v1.ssh_keys_connect import SshKeysServiceClient
from zeish.cloud.control.v1.support_connect import SupportServiceClient
from zeish.cloud.control.v1.templates_connect import TemplateServiceClient
from zeish.cloud.control.v1.usage_connect import UsageServiceClient
from zeish.cloud.control.v1.users_connect import UsersServiceClient
from zeish.desktop.v1.desktop_connect import DesktopServiceClient
from zeish.events.v1.events_connect import EventServiceClient
from zeish.sandbox.control.v1.control_connect import SandboxControlServiceClient
from zeish.sandbox.data.v1.data_connect import SandboxDataServiceClient
from zeish.sandbox.exec.v1.exec_connect import ExecServiceClient

T = TypeVar("T")

_REPEATABLE = RETRY_SAFE | RETRY_KEYED


class DataPlane(Protocol):
    exec: Any  # ExecServiceClient-shaped
    data: Any  # SandboxDataServiceClient-shaped
    events: Any  # EventServiceClient-shaped
    desktop: Any  # DesktopServiceClient-shaped


class Backend(Protocol):
    control: Any  # SandboxControlServiceClient-shaped
    templates: Any
    policies: Any
    secrets: Any
    ssh_keys: Any
    access: Any
    resources: Any
    files: Any
    organizations: Any
    usage: Any
    billing: Any
    limits: Any
    audit: Any
    users: Any
    auth: Any
    support: Any

    def data_plane(self, sandbox_rpc_url: str) -> DataPlane: ...

    async def aclose(self) -> None: ...


class _DataPlane:
    def __init__(
        self, exec_client: Any, data_client: Any, events_client: Any, desktop_client: Any
    ) -> None:
        self.exec = exec_client
        self.data = data_client
        self.events = events_client
        self.desktop = desktop_client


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
        self.secrets = SecretsServiceClient(base, **common)
        self.ssh_keys = SshKeysServiceClient(base, **common)
        self.access = ProgrammaticAccessServiceClient(base, **common)
        self.resources = ResourceServiceClient(base, **common)
        self.files = FilesServiceClient(base, **common)
        self.organizations = OrganizationsServiceClient(base, **common)
        self.usage = UsageServiceClient(base, **common)
        self.billing = BillingServiceClient(base, **common)
        self.limits = LimitsServiceClient(base, **common)
        self.audit = AuditServiceClient(base, **common)
        self.users = UsersServiceClient(base, **common)
        self.auth = AuthServiceClient(base, **common)
        self.support = SupportServiceClient(base, **common)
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
                EventServiceClient(sandbox_rpc_url, **kw),
                DesktopServiceClient(sandbox_rpc_url, **kw),
            )
            self._planes[sandbox_rpc_url] = plane
        return plane

    async def aclose(self) -> None:
        for plane in self._planes.values():
            await plane.exec.close()
            await plane.data.close()
            await plane.events.close()
            await plane.desktop.close()
        for client in (
            self.control,
            self.templates,
            self.policies,
            self.secrets,
            self.ssh_keys,
            self.access,
            self.resources,
            self.files,
            self.organizations,
            self.usage,
            self.billing,
            self.limits,
            self.audit,
            self.users,
            self.auth,
            self.support,
        ):
            await client.close()
        self._planes.clear()


async def call(
    fn: Callable[[], Awaitable[T]],
    options: ClientOptions,
    *,
    context: str,
    retry: bool = True,
) -> T:
    """Run one unary call with the SDK retry policy; raise translated errors.

    ``context`` names the RPC, and ``sdks/spec/spec.json`` says which RPCs are safe to
    repeat: a lost response to any other could make it run twice. ``retry=False`` is for a
    request that makes an otherwise safe RPC unsafe.
    """
    policy = options.retry
    retry = retry and context in _REPEATABLE
    attempt = 0
    while True:
        try:
            return await fn()
        except ConnectError as err:
            attempt += 1
            if not retry or err.code.value not in RETRY_CODES or attempt >= policy.attempts:
                raise translate(err, context) from err
            await asyncio.sleep(backoff(attempt, options))


def backoff(attempt: int, options: ClientOptions) -> float:
    cap = min(options.retry.max_backoff, options.retry.initial_backoff * (2 ** (attempt - 1)))
    return random.uniform(cap / 2, cap)
