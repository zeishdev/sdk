"""Account APIs: organizations, usage, billing, limits, audit log, the current user and
permission checks.

Most of these services answer with free-form JSON, returned as plain ``dict``/``list``
values. The organization is taken from the credential, so no method asks for one.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.protobuf.json_format import MessageToDict

from zeish._cloud import _Cloud, _decode, _payload
from zeish.cloud.control.v1 import audit_pb2 as aupb
from zeish.cloud.control.v1 import auth_pb2 as apb
from zeish.cloud.control.v1 import billing_pb2 as bpb
from zeish.cloud.control.v1 import limits_pb2 as lpb
from zeish.cloud.control.v1 import organizations_pb2 as opb
from zeish.cloud.control.v1 import support_pb2 as spb
from zeish.cloud.control.v1 import usage_pb2 as upb
from zeish.cloud.control.v1 import users_pb2 as uspb


@dataclass(frozen=True)
class SupportFile:
    """A downloaded support attachment."""

    file_name: str
    content_type: str
    content: bytes


class AsyncOrganizations(_Cloud):
    """``client.organizations``. Listing organizations needs a user session; API keys are
    rejected."""

    async def _org(self, method: str, idempotent: bool = False, **fields: Any) -> Any:
        resp = await self._call(
            "organizations", method, opb.OrganizationsRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def list(self) -> list[dict[str, Any]]:
        return await self._org("list_organizations", True)

    async def members(self) -> list[dict[str, Any]]:
        return await self._org("list_members", True)

    async def roles(self) -> list[dict[str, Any]]:
        return await self._org("list_roles", True)

    async def invites(self) -> list[dict[str, Any]]:
        return await self._org("list_invites", True)

    async def invite(self, email: str, role_id: str) -> dict[str, Any]:
        return await self._org("invite_member", json=_payload(email=email, roleId=role_id))

    async def cancel_invite(self, invite_id: str) -> None:
        await self._org("cancel_invite", resource_id=invite_id)

    async def remove_member(self, member_id: str) -> None:
        await self._org("remove_member", resource_id=member_id)

    async def accept_invite(self, token: str) -> dict[str, Any]:
        return await self._org("accept_invite", token=token)


class AsyncUsage(_Cloud):
    """``client.usage``."""

    async def _usage(self, method: str, **fields: Any) -> Any:
        resp = await self._call("usage", method, upb.UsageRequest(**fields), idempotent=True)
        return _decode(resp)

    async def organization(self) -> dict[str, Any]:
        """Organization totals."""
        return await self._usage("get_organization_usage")

    async def sandboxes(
        self, *, page: int = 0, page_size: int = 0, state: str = ""
    ) -> dict[str, Any]:
        """Per-sandbox usage across the organization."""
        return await self._usage(
            "get_organization_sandbox_usage", page=page, page_size=page_size, state=state
        )

    async def sandbox(self, sandbox_id: str, *, start: str = "", end: str = "") -> dict[str, Any]:
        """Usage of one sandbox; ``start`` and ``end`` are RFC 3339."""
        return await self._usage(
            "get_sandbox_usage", sandbox_id=sandbox_id, **{"from": start}, to=end
        )

    async def state_history(
        self, sandbox_id: str, *, start: str = "", end: str = ""
    ) -> dict[str, Any]:
        """When one sandbox was in each state, oldest first; ``start`` and ``end`` are RFC 3339."""
        return await self._usage(
            "get_sandbox_state_history", sandbox_id=sandbox_id, **{"from": start}, to=end
        )


class AsyncBilling(_Cloud):
    """``client.billing``. Nothing is charged by this client: checkout returns a URL to
    complete in a browser."""

    async def _billing(self, method: str, idempotent: bool = True, **fields: Any) -> Any:
        resp = await self._call(
            "billing", method, bpb.BillingRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def usage(self, *, start: str = "", end: str = "") -> dict[str, Any]:
        return await self._billing("get_usage", **{"from": start}, to=end)

    async def estimate(self) -> dict[str, Any]:
        return await self._billing("get_estimate")

    async def invoices(self) -> dict[str, Any]:
        """``{"organizationId": ..., "invoices": [...]}``."""
        return await self._billing("list_invoices")

    async def invoice(self, invoice_id: str) -> dict[str, Any]:
        return await self._billing("get_invoice", invoice_id=invoice_id)

    async def pricing(self) -> dict[str, Any]:
        return await self._billing("get_pricing")

    async def status(self) -> dict[str, Any]:
        return await self._billing("get_status")

    async def credits(self) -> dict[str, Any]:
        return await self._billing("get_credits")

    async def health(self) -> dict[str, Any]:
        """Metering health (needs BILLING_MANAGE)."""
        return await self._billing("get_health")

    async def portal_session(self, *, return_url: str = "") -> dict[str, Any]:
        """A billing portal URL."""
        return await self._billing("create_portal_session", False, return_url=return_url)

    async def checkout_session(
        self, plan_id: str, *, success_url: str = "", cancel_url: str = ""
    ) -> dict[str, Any]:
        """A checkout URL for a plan. Nothing is charged until it is completed."""
        return await self._billing(
            "create_checkout_session",
            False,
            plan_id=plan_id,
            success_url=success_url,
            cancel_url=cancel_url,
        )

    async def redeem_coupon(self, code: str) -> dict[str, Any]:
        return await self._billing("redeem_coupon", False, code=code)


_LIMITS = (
    "max_sandboxes",
    "max_cpu_cores",
    "max_memory_mb",
    "max_requests_per_minute",
    "max_monthly_requests",
    "max_concurrent_episodes",
    "max_creates_per_second",
    "max_queued_creates",
    "max_volumes",
    "max_storage_gb",
)


class AsyncLimits(_Cloud):
    """``client.limits``. A limit that is not set is absent from the result."""

    async def get(self) -> dict[str, Any]:
        resp = await self._call(
            "limits", "get_organization_limits", lpb.GetOrganizationLimitsRequest(), idempotent=True
        )
        return MessageToDict(resp.limits)

    async def update(self, *, clear: Iterable[str] = (), **limits: int) -> dict[str, Any]:
        """Set limits by name (``max_sandboxes=10``) and remove others with ``clear``
        (``clear=["max_cpu_cores"]``). Names are those of :data:`LIMITS`."""
        fields: dict[str, Any] = {}
        for name, value in limits.items():
            if name not in _LIMITS:
                raise ValueError(f"unknown limit {name!r}; choose from {', '.join(_LIMITS)}")
            fields[name] = value
        for name in clear:
            if name not in _LIMITS:
                raise ValueError(f"unknown limit {name!r}; choose from {', '.join(_LIMITS)}")
            if name in fields:
                raise ValueError(f"{name} is both set and cleared")
            fields[f"clear_{name}"] = True
        if not fields:
            raise ValueError("nothing to update; pass at least one field")
        resp = await self._call(
            "limits",
            "update_organization_limits",
            lpb.UpdateOrganizationLimitsRequest(**fields),
        )
        return MessageToDict(resp.limits)


LIMITS = _LIMITS


class AsyncAudit(_Cloud):
    """``client.audit``."""

    async def logs(self, *, limit: int = 0, offset: int = 0) -> list[dict[str, Any]]:
        resp = await self._call(
            "audit", "get_logs", aupb.AuditRequest(limit=limit, offset=offset), idempotent=True
        )
        return _decode(resp)


class AsyncUsers(_Cloud):
    """``client.users``."""

    async def current(self) -> dict[str, Any]:
        """The user the credential belongs to."""
        resp = await self._call(
            "users", "get_current_user", uspb.GetCurrentUserRequest(), idempotent=True
        )
        return _decode(resp)


class AsyncAuth(_Cloud):
    """``client.auth``."""

    async def check_permissions(self) -> dict[str, Any]:
        """The permissions the credential holds in its organization."""
        resp = await self._call("auth", "check_permissions", apb.AuthRequest(), idempotent=True)
        return _decode(resp)


class AsyncSupport(_Cloud):
    """``client.support``: support tickets, scoped to the signed-in user (staff tooling is not
    part of the SDK)."""

    async def _ticket(self, method: str, idempotent: bool = False, **fields: Any) -> Any:
        resp = await self._call(
            "support", method, spb.SupportRequest(**fields), idempotent=idempotent
        )
        return _decode(resp)

    async def list(self) -> list[dict[str, Any]]:
        """Your tickets (the server wraps them as ``{"tickets": [...]}``)."""
        return (await self._ticket("list_tickets", True)).get("tickets", [])

    async def get(self, ticket_id: str) -> dict[str, Any]:
        """A ticket with its messages."""
        return await self._ticket("get_ticket", True, ticket_id=ticket_id)

    async def create(self, subject: str, body: str, *, sandbox_id: str = "") -> dict[str, Any]:
        """Open a ticket, optionally about one sandbox."""
        return await self._ticket(
            "create_ticket", subject=subject, body=body, sandbox_id=sandbox_id
        )

    async def reply(self, ticket_id: str, body: str) -> dict[str, Any]:
        return await self._ticket("reply_ticket", ticket_id=ticket_id, body=body)

    async def resolve(self, ticket_id: str) -> dict[str, Any]:
        return await self._ticket("resolve_ticket", ticket_id=ticket_id)

    async def attach(
        self,
        ticket_id: str,
        message_id: str,
        file: bytes | str | os.PathLike[str],
        *,
        file_name: str | None = None,
    ) -> dict[str, Any]:
        """Add a file to a message you wrote (``create`` and ``reply`` return its
        ``messageId``). ``file`` is the bytes or a path; at most 10 MB and 5 files per message."""
        if isinstance(file, bytes):
            content, name = file, file_name
        else:
            path = os.fspath(file)
            content = await asyncio.to_thread(Path(path).read_bytes)
            name = file_name or os.path.basename(path)
        if not name:
            raise ValueError("file_name is required when passing bytes")
        resp = await self._call(
            "support",
            "upload_attachment",
            spb.UploadSupportAttachmentRequest(
                ticket_id=ticket_id, message_id=message_id, file_name=name, content=content
            ),
            idempotent=False,
        )
        return _decode(resp)

    async def download(self, attachment_id: str) -> SupportFile:
        """Fetch an attachment (its id is in ``get``)."""
        resp = await self._call(
            "support",
            "download_attachment",
            spb.DownloadSupportAttachmentRequest(attachment_id=attachment_id),
            idempotent=True,
        )
        return SupportFile(resp.file_name, resp.content_type, bytes(resp.content))
