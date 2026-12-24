"""Organization APIs: secrets, SSH keys, API keys and identity mappings, networks, volumes
and regions.

The secrets, SSH key and API key services answer with free-form JSON, returned here as
plain ``dict``/``list`` values. Resource (networks, volumes, regions) returns dataclasses.
The organization is taken from the credential, so no method asks for one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from google.protobuf.json_format import MessageToDict

from zeish.cloud.control.v1 import files_pb2 as fpb
from zeish.cloud.control.v1 import internet_policy_pb2 as ipb
from zeish.cloud.control.v1 import programmatic_access_pb2 as apb
from zeish.cloud.control.v1 import resources_pb2 as rpb
from zeish.cloud.control.v1 import secrets_pb2 as spb
from zeish.cloud.control.v1 import ssh_keys_pb2 as kpb


def _payload(**fields: Any) -> str:
    """The serialized ``json`` field the JSON services carry; unset values are dropped."""
    return json.dumps({k: v for k, v in fields.items() if v is not None})


def _decode(resp: Any) -> Any:
    return MessageToDict(resp.json) if resp.HasField("json") else None


class _Cloud:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def _call(
        self, service: str, method: str, request: Any, *, idempotent: bool = False
    ) -> Any:
        return await self._client._control(method, request, idempotent=idempotent, service=service)


class AsyncSecrets(_Cloud):
    """``client.secrets``. Secret values are write-only: reads never return them."""

    async def _secrets(self, method: str, idempotent: bool = False, **fields: Any) -> Any:
        resp = await self._call(
            "secrets", method, spb.SecretsRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def list(self) -> list[dict[str, Any]]:
        return await self._secrets("list_secrets", True)

    async def get(self, secret_id: str) -> dict[str, Any]:
        return await self._secrets("get_secret", True, secret_id=secret_id)

    async def create(
        self,
        name: str,
        value: str,
        *,
        provider: str = "vault",
        provider_key: str | None = None,
        format: str = "plaintext",  # noqa: A002 - mirrors the API field.
    ) -> dict[str, Any]:
        """``provider`` is ``vault``, ``aws_secrets_manager`` or ``gcp_secret_manager``;
        ``format`` is ``plaintext`` or ``json``."""
        body = _payload(
            name=name, provider=provider, providerKey=provider_key, format=format, value=value
        )
        return await self._secrets("create_secret", json=body)

    async def update(
        self,
        secret_id: str,
        *,
        name: str | None = None,
        value: str | None = None,
        format: str | None = None,  # noqa: A002 - mirrors the API field.
        version: str | None = None,
    ) -> dict[str, Any]:
        body = _payload(name=name, value=value, format=format, version=version)
        if body == "{}":
            raise ValueError("nothing to update; pass at least one field")
        return await self._secrets("update_secret", secret_id=secret_id, json=body)

    async def delete(self, secret_id: str) -> None:
        await self._secrets("delete_secret", secret_id=secret_id)

    async def grant(
        self,
        secret_id: str,
        sandbox_id: str,
        *,
        env: str | None = None,
        file: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        """Expose a secret to a sandbox as an environment variable (``env``) or a file
        (``file``). ``mode`` is ``startup`` or ``command``."""
        target, name = _grant_target(env, file)
        body = _payload(sandboxId=sandbox_id, target=target, targetName=name, mode=mode)
        return await self._secrets("grant_secret", secret_id=secret_id, json=body)

    async def lease(self, sandbox_id: str, operation: str = "command") -> dict[str, Any]:
        """Mint a short-lived lease for a sandbox's granted secrets (``startup``,
        ``command`` or ``file``)."""
        return await self._secrets(
            "mint_secret_lease", sandbox_id=sandbox_id, json=_payload(operation=operation)
        )

    async def list_grants(self, sandbox_id: str) -> list[dict[str, Any]]:
        return await self._secrets("list_sandbox_secret_grants", True, sandbox_id=sandbox_id)

    async def add_grant(
        self,
        sandbox_id: str,
        secret_id: str,
        *,
        env: str | None = None,
        file: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        target, name = _grant_target(env, file)
        body = _payload(secretId=secret_id, target=target, targetName=name, mode=mode)
        return await self._secrets("grant_sandbox_secret", sandbox_id=sandbox_id, json=body)

    async def revoke_grant(self, sandbox_id: str, grant_id: str) -> None:
        await self._secrets("revoke_sandbox_secret", sandbox_id=sandbox_id, grant_id=grant_id)


def _grant_target(env: str | None, file: str | None) -> tuple[str, str]:
    if (env is None) == (file is None):
        raise ValueError("pass exactly one of env or file")
    return ("env", env) if env is not None else ("file", file or "")


class AsyncSshKeys(_Cloud):
    """``client.ssh_keys``."""

    async def list(self) -> list[dict[str, Any]]:
        resp = await self._call(
            "ssh_keys", "list_ssh_keys", kpb.ListSshKeysRequest(), idempotent=True
        )
        return _decode(resp)

    async def add(self, name: str, public_key: str) -> dict[str, Any]:
        resp = await self._call(
            "ssh_keys", "create_ssh_key", kpb.CreateSshKeyRequest(name=name, public_key=public_key)
        )
        return _decode(resp)

    async def create_managed(self, name: str) -> dict[str, Any]:
        """Have the server generate the key pair. The response carries the private key,
        which is shown only once. User sessions only; API keys cannot do this."""
        resp = await self._call(
            "ssh_keys", "create_ssh_key", kpb.CreateSshKeyRequest(name=name, is_managed=True)
        )
        return _decode(resp)

    async def delete(self, key_id: str) -> None:
        await self._call("ssh_keys", "delete_ssh_key", kpb.DeleteSshKeyRequest(id=key_id))


class AsyncApiKeys(_Cloud):
    """``client.api_keys``. User sessions only: the API refuses API-key credentials."""

    async def _access(self, method: str, idempotent: bool = False, **fields: Any) -> Any:
        resp = await self._call(
            "access", method, apb.ProgrammaticAccessRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def list(self) -> list[dict[str, Any]]:
        return await self._access("list_api_keys", True)

    async def create(
        self, name: str, permissions: list[str], *, expires_at: str | None = None
    ) -> dict[str, Any]:
        """The response is the only time the token is shown. ``permissions`` are names such
        as ``MACHINE_READ``; ``expires_at`` is RFC 3339."""
        body = _payload(name=name, permissions=permissions, expiresAt=expires_at)
        return await self._access("create_api_key", json=body)

    async def revoke(self, api_key_id: str) -> None:
        await self._access("revoke_api_key", api_key_id=api_key_id)

    async def list_identity_mappings(self, provider: str | None = None) -> list[dict[str, Any]]:
        return await self._access(
            "list_external_identity_mappings", True, **({"provider": provider} if provider else {})
        )

    async def create_identity_mapping(
        self, external_organization_id: str, external_user_id: str, user_id: str
    ) -> dict[str, Any]:
        # `arin` is the only provider the API accepts.
        body = _payload(
            provider="arin",
            externalOrganizationId=external_organization_id,
            externalUserId=external_user_id,
            userId=user_id,
        )
        return await self._access("create_external_identity_mapping", json=body)

    async def delete_identity_mapping(self, mapping_id: str) -> None:
        await self._access("delete_external_identity_mapping", mapping_id=mapping_id)


@dataclass(frozen=True)
class Network:
    id: str
    name: str
    slug: str
    region: str
    created_at: str

    @classmethod
    def from_proto(cls, n: rpb.Network) -> Network:
        return cls(n.id, n.name, n.slug, n.region, n.created_at)


@dataclass(frozen=True)
class VolumeDownloadLink:
    """A short-lived link to a volume as a ``.tar.gz``. ``GET`` it with any HTTP client and no
    credentials: the link itself authorizes the download, so treat it like a secret."""

    url: str
    expires_in_seconds: int


@dataclass(frozen=True)
class Volume:
    id: str
    name: str
    slug: str
    region: str
    size_gb: int
    created_at: str

    @classmethod
    def from_proto(cls, v: rpb.Volume) -> Volume:
        return cls(v.id, v.name, v.slug, v.region, v.size_gb, v.created_at)


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    location: str


class AsyncNetworks(_Cloud):
    """``client.networks``. Every network call needs the ORG_MANAGE permission."""

    async def list(self) -> list[Network]:
        resp = await self._call(
            "resources", "list_networks", rpb.ListNetworksRequest(), idempotent=True
        )
        return [Network.from_proto(n) for n in resp.networks]

    async def get(self, network_id: str) -> Network:
        resp = await self._call(
            "resources", "get_network", rpb.GetNetworkRequest(id=network_id), idempotent=True
        )
        return Network.from_proto(resp.network)

    async def create(self, name: str, region: str, *, slug: str | None = None) -> Network:
        resp = await self._call(
            "resources",
            "create_network",
            rpb.CreateNetworkRequest(
                input=rpb.NetworkInput(name=name, region=region, slug=slug or "")
            ),
        )
        return Network.from_proto(resp.network)

    async def update(
        self,
        network_id: str,
        *,
        name: str | None = None,
        slug: str | None = None,
        region: str | None = None,
    ) -> Network:
        if name is None and slug is None and region is None:
            raise ValueError("nothing to update; pass at least one field")
        resp = await self._call(
            "resources",
            "update_network",
            rpb.UpdateNetworkRequest(id=network_id, name=name, slug=slug, region=region),
        )
        return Network.from_proto(resp.network)

    async def delete(self, network_id: str) -> Network:
        resp = await self._call(
            "resources", "delete_network", rpb.DeleteNetworkRequest(id=network_id)
        )
        return Network.from_proto(resp.network)


class AsyncVolumes(_Cloud):
    """``client.volumes``."""

    async def list(self) -> list[Volume]:
        resp = await self._call(
            "resources", "list_volumes", rpb.ListVolumesRequest(), idempotent=True
        )
        return [Volume.from_proto(v) for v in resp.volumes]

    async def get(self, volume_id: str) -> Volume:
        resp = await self._call(
            "resources", "get_volume", rpb.GetVolumeRequest(id=volume_id), idempotent=True
        )
        return Volume.from_proto(resp.volume)

    async def create(
        self, name: str, region: str, size_gb: int, *, slug: str | None = None
    ) -> Volume:
        resp = await self._call(
            "resources",
            "create_volume",
            rpb.CreateVolumeRequest(
                input=rpb.VolumeInput(name=name, region=region, size_gb=size_gb, slug=slug or "")
            ),
        )
        return Volume.from_proto(resp.volume)

    async def update(
        self,
        volume_id: str,
        *,
        name: str | None = None,
        slug: str | None = None,
        region: str | None = None,
        size_gb: int | None = None,
    ) -> Volume:
        if name is None and slug is None and region is None and size_gb is None:
            raise ValueError("nothing to update; pass at least one field")
        resp = await self._call(
            "resources",
            "update_volume",
            rpb.UpdateVolumeRequest(
                id=volume_id, name=name, slug=slug, region=region, size_gb=size_gb
            ),
        )
        return Volume.from_proto(resp.volume)

    async def list_files(self, volume_id: str, path: str = "/") -> Any:
        """List a directory of a volume (decoded JSON)."""
        resp = await self._call(
            "files",
            "list_volume_directory",
            fpb.VolumeFilesRequest(volume_id=volume_id, path=path),
            idempotent=True,
        )
        return _decode(resp)

    async def read_file(self, volume_id: str, path: str) -> str:
        """Read a text file from a volume."""
        resp = await self._call(
            "files",
            "read_volume_file",
            fpb.VolumeFilesRequest(volume_id=volume_id, path=path),
            idempotent=True,
        )
        return (_decode(resp) or {}).get("content", "")

    async def download_link(self, volume_id: str) -> VolumeDownloadLink:
        """A link that downloads the whole volume as a ``.tar.gz``. Needs organization
        manage rights."""
        resp = await self._call(
            "files",
            "create_volume_download_link",
            fpb.VolumeFilesRequest(volume_id=volume_id),
            idempotent=False,
        )
        body = _decode(resp) or {}
        base = self._client.options.api_url
        return VolumeDownloadLink(f"{base}{body['path']}", int(body["expiresInSeconds"]))

    async def delete(self, volume_id: str) -> Volume:
        resp = await self._call("resources", "delete_volume", rpb.DeleteVolumeRequest(id=volume_id))
        return Volume.from_proto(resp.volume)


class AsyncRegions(_Cloud):
    """``client.regions``."""

    async def list(self) -> list[Region]:
        resp = await self._call(
            "resources", "list_regions", rpb.ListRegionsRequest(), idempotent=True
        )
        return [Region(r.id, r.name, r.location) for r in resp.regions]


class AsyncInternetPolicies(_Cloud):
    """``client.internet_policies``: outbound access rules at the organization, template or
    sandbox layer. A sandbox or template without a rule inherits the layer above."""

    async def _policy(self, method: str, idempotent: bool, **fields: Any) -> Any:
        resp = await self._call(
            "policies", method, ipb.InternetPolicyRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def list(self) -> Any:
        return await self._policy("list_policies", True)

    async def get(self, *, sandbox_id: str | None = None, template_id: str | None = None) -> Any:
        """The rule at one layer: a sandbox, a template, or (with neither) the organization."""
        _one_layer(sandbox_id, template_id)
        if sandbox_id:
            return await self._policy("get_sandbox_policy", True, sandbox_id=sandbox_id)
        if template_id:
            return await self._policy("get_template_policy", True, template_id=template_id)
        return await self._policy("get_organization_policy", True)

    async def set(
        self,
        policy: Any,
        *,
        sandbox_id: str | None = None,
        template_id: str | None = None,
    ) -> Any:
        """Set the rule at one layer. ``policy`` is an :class:`zeish.InternetPolicy` or a
        JSON-serializable dict; ``None`` returns a sandbox or template to inheritance."""
        _one_layer(sandbox_id, template_id)
        if policy is None and not (sandbox_id or template_id):
            raise ValueError("the organization rule cannot be reset; pass a policy")
        if policy is None:
            document = "null"
        elif hasattr(policy, "to_json"):
            document = policy.to_json()
        else:
            document = json.dumps(policy)
        if sandbox_id:
            return await self._policy(
                "update_sandbox_policy", False, sandbox_id=sandbox_id, json=document
            )
        if template_id:
            return await self._policy(
                "update_template_policy", False, template_id=template_id, json=document
            )
        return await self._policy("update_organization_policy", False, json=document)


def _one_layer(sandbox_id: str | None, template_id: str | None) -> None:
    if sandbox_id and template_id:
        raise ValueError("pass sandbox_id or template_id, not both")
