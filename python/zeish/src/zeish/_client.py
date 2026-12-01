"""``AsyncZeish``: the async entry point. ``Zeish`` (sync) is a façade over it."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from zeish._config import ClientOptions
from zeish._errors import NotSupportedError
from zeish._sandbox import AsyncSandbox, AsyncSandboxes
from zeish._transport import Backend, ConnectBackend, call
from zeish.cloud.control.v1 import templates_pb2 as tpb


@dataclass(frozen=True)
class TemplateInfo:
    id: str
    name: str
    registry_path: str
    cpu: int
    memory_mb: int
    storage_gb: int

    @classmethod
    def from_proto(cls, t: tpb.Template) -> TemplateInfo:
        return cls(t.id, t.name, t.registry_path, t.cpu_cores, t.memory_mb, t.storage_gb)


class AsyncTemplates:
    """``client.templates``."""

    def __init__(self, client: AsyncZeish) -> None:
        self._client = client

    async def get(self, template_id: str) -> TemplateInfo:
        resp = await self._client._control(
            "get_template",
            tpb.GetTemplateRequest(id=template_id),
            idempotent=True,
            service="templates",
        )
        return TemplateInfo.from_proto(resp.template)

    async def list(self, scope: str = "") -> list[TemplateInfo]:
        resp = await self._client._control(
            "list_templates",
            tpb.ListTemplatesRequest(scope=scope),
            idempotent=True,
            service="templates",
        )
        return [TemplateInfo.from_proto(t) for t in resp.templates]

    async def from_image(self, image: str, *, wait: bool = True) -> TemplateInfo:
        """Template from an OCI image ref, cached by digest.

        HOOK(P1-3): ``CreateTemplate{source.oci_image_ref}``; poll ``Template.image.state``
        to READY when ``wait``, and expose the image's WorkingDir/Env/User as exec defaults.
        """
        raise NotSupportedError(
            f"templates from OCI images (P1-3) are not served yet; create a template for {image!r} "
            "in the dashboard and pass its id"
        )


class AsyncZeish:
    """Async Zeish client.

    >>> async with AsyncZeish() as z:
    ...     sb = await z.sandboxes.create(template="tmpl_...")
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        api_url: str | None = None,
        backend: Backend | None = None,
        **options: Any,
    ) -> None:
        self.options = ClientOptions.resolve(api_key=api_key, api_url=api_url, **options)
        self._backend: Backend = backend or ConnectBackend(self.options)
        self._ephemeral: dict[str, AsyncSandbox] = {}
        self.sandboxes = AsyncSandboxes(self)
        self.templates = AsyncTemplates(self)

    async def __aenter__(self) -> AsyncZeish:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Destroy ephemeral sandboxes this client created, then close connections."""
        pending = list(self._ephemeral.values())
        await asyncio.gather(*(sb.destroy() for sb in pending), return_exceptions=True)
        await self._backend.aclose()

    # -- internal ------------------------------------------------------------------------

    def _track(self, sb: AsyncSandbox, *, ephemeral: bool = False) -> AsyncSandbox:
        if ephemeral:
            self._ephemeral[sb.id] = sb
        return sb

    def _forget(self, sandbox_id: str) -> None:
        self._ephemeral.pop(sandbox_id, None)

    async def _control(
        self,
        method: str,
        request: Any,
        *,
        idempotent: bool,
        timeout: float | None = None,  # noqa: ASYNC109 - RPC timeout is part of the API.
        service: str = "control",
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        fn = getattr(getattr(self._backend, service), method)
        headers = self.options.auth_headers()
        if extra_headers:
            headers.update(extra_headers)
        timeout_ms = int((timeout or self.options.request_timeout) * 1000)
        return await call(
            lambda: fn(request, headers=headers, timeout_ms=timeout_ms),
            self.options,
            idempotent=idempotent,
            context=method,
        )
