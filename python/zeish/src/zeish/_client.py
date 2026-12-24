"""``AsyncZeish``: the async entry point. ``Zeish`` (sync) is a façade over it."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from zeish._account import (
    AsyncAudit,
    AsyncAuth,
    AsyncBilling,
    AsyncLimits,
    AsyncOrganizations,
    AsyncSupport,
    AsyncUsage,
    AsyncUsers,
)
from zeish._cloud import (
    AsyncApiKeys,
    AsyncInternetPolicies,
    AsyncNetworks,
    AsyncRegions,
    AsyncSecrets,
    AsyncSshKeys,
    AsyncVolumes,
)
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
    # For templates built from an image or Dockerfile: ``pending``, ``importing``, ``ready`` or
    # ``failed`` (image) and ``queued``, ``building``, ``succeeded`` or ``failed`` (build).
    # Empty when the template has no image or build.
    image_state: str = ""
    image_failure_reason: str = ""
    build_state: str = ""
    build_failure_reason: str = ""
    # The operating system of sandboxes from this template, such as ``linux``.
    guest_os: str = ""

    @classmethod
    def from_proto(cls, t: tpb.Template) -> TemplateInfo:
        image_state = build_state = ""
        if t.HasField("image") and t.image.state:
            image_state = tpb.TemplateImageState.Name(t.image.state).removeprefix(
                "TEMPLATE_IMAGE_STATE_"
            )
        if t.HasField("build") and t.build.state:
            build_state = tpb.TemplateBuildState.Name(t.build.state).removeprefix(
                "TEMPLATE_BUILD_STATE_"
            )
        return cls(
            t.id,
            t.name,
            t.registry_path,
            t.cpu_cores,
            t.memory_mb,
            t.storage_gb,
            image_state.lower(),
            t.image.failure_reason,
            build_state.lower(),
            t.build.failure_reason,
            t.guest_os,
        )


@dataclass(frozen=True)
class Ingress:
    """A port a template exposes by default."""

    internal_port: int
    external_port: int | None = None
    protocol: str = "tcp"  # tcp or udp
    access: str = "org"  # org or public

    def to_proto(self) -> tpb.IngressExposure:
        return tpb.IngressExposure(
            mode="raw_l4",
            protocol=self.protocol,
            internal_port=self.internal_port,
            external_port=self.external_port or 0,
            access_policy=self.access,
        )


@dataclass(frozen=True)
class TemplateVersion:
    id: str
    template_id: str
    version_number: int
    name: str
    change_type: str
    created_at: str

    @classmethod
    def from_proto(cls, v: tpb.TemplateVersion) -> TemplateVersion:
        return cls(v.id, v.template_id, v.version_number, v.name, v.change_type, v.created_at)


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

    async def create(
        self,
        name: str | None = None,
        *,
        image: str | None = None,
        build_context: str | None = None,
        dockerfile: str | None = None,
        build_target: str | None = None,
        build_args: dict[str, str] | None = None,
        description: str | None = None,
        registry_path: str | None = None,
        cpu_cores: int | None = None,
        memory_mb: int | None = None,
        storage_gb: int | None = None,
        icon_url: str | None = None,
        public: bool | None = None,
        ingress: list[Ingress] | None = None,
        source_template_id: str | None = None,
    ) -> TemplateInfo:
        """Create a template from an OCI image (``image``), a Dockerfile build context
        (``build_context``: a git or tarball URL) or a ``registry_path``. With an image or
        build context the call is idempotent on the resolved digest; poll ``get`` until the
        image is ready."""
        if image and build_context:
            raise ValueError("pass image or build_context, not both")
        if not (image or build_context) and not (name and registry_path):
            raise ValueError("name and registry_path are required without image or build_context")
        fields: dict[str, Any] = {
            "name": name,
            "description": description,
            "registry_path": registry_path,
            "cpu_cores": cpu_cores,
            "memory_mb": memory_mb,
            "storage_gb": storage_gb,
            "icon_url": icon_url,
            "is_public": public,
            "source_template_id": source_template_id,
        }
        request = tpb.CreateTemplateRequest(
            input=tpb.TemplateInput(
                **{k: v for k, v in fields.items() if v is not None},
                ingress=[i.to_proto() for i in ingress or []],
            )
        )
        if image:
            request.source.oci_image_ref = image
        elif build_context:
            context = request.source.build_context
            context.context_url = build_context
            context.dockerfile = dockerfile or ""
            context.target = build_target or ""
            context.build_args.update(build_args or {})
        resp = await self._client._control(
            "create_template", request, idempotent=False, service="templates"
        )
        return TemplateInfo.from_proto(resp.template)

    async def update(
        self,
        template_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        registry_path: str | None = None,
        cpu_cores: int | None = None,
        memory_mb: int | None = None,
        storage_gb: int | None = None,
        icon_url: str | None = None,
        public: bool | None = None,
        ingress: list[Ingress] | None = None,
    ) -> TemplateInfo:
        """Update the given fields. ``ingress`` replaces the default ports; an empty list
        clears them."""
        fields: dict[str, Any] = {
            "name": name,
            "description": description,
            "registry_path": registry_path,
            "cpu_cores": cpu_cores,
            "memory_mb": memory_mb,
            "storage_gb": storage_gb,
            "icon_url": icon_url,
            "is_public": public,
        }
        fields = {k: v for k, v in fields.items() if v is not None}
        if not fields and ingress is None:
            raise ValueError("nothing to update; pass at least one field")
        request = tpb.UpdateTemplateRequest(
            id=template_id,
            **fields,
            ingress=[i.to_proto() for i in ingress or []],
            set_ingress=ingress is not None,
        )
        resp = await self._client._control(
            "update_template", request, idempotent=False, service="templates"
        )
        return TemplateInfo.from_proto(resp.template)

    async def delete(self, template_id: str) -> TemplateInfo:
        resp = await self._client._control(
            "delete_template",
            tpb.DeleteTemplateRequest(id=template_id),
            idempotent=False,
            service="templates",
        )
        return TemplateInfo.from_proto(resp.template)

    async def versions(self, template_id: str) -> list[TemplateVersion]:
        resp = await self._client._control(
            "list_template_versions",
            tpb.ListTemplateVersionsRequest(id=template_id),
            idempotent=True,
            service="templates",
        )
        return [TemplateVersion.from_proto(v) for v in resp.versions]

    async def revert(self, template_id: str, version_id: str) -> TemplateInfo:
        resp = await self._client._control(
            "revert_template",
            tpb.RevertTemplateRequest(id=template_id, version_id=version_id),
            idempotent=False,
            service="templates",
        )
        return TemplateInfo.from_proto(resp.template)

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
        self.secrets = AsyncSecrets(self)
        self.ssh_keys = AsyncSshKeys(self)
        self.api_keys = AsyncApiKeys(self)
        self.networks = AsyncNetworks(self)
        self.volumes = AsyncVolumes(self)
        self.regions = AsyncRegions(self)
        self.internet_policies = AsyncInternetPolicies(self)
        self.organizations = AsyncOrganizations(self)
        self.usage = AsyncUsage(self)
        self.billing = AsyncBilling(self)
        self.limits = AsyncLimits(self)
        self.audit = AsyncAudit(self)
        self.users = AsyncUsers(self)
        self.auth = AsyncAuth(self)
        self.support = AsyncSupport(self)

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
