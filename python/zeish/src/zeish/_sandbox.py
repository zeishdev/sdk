"""Sandboxes: lifecycle on the control plane, and the per-sandbox data-plane session."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from connectrpc.errors import ConnectError

from zeish._errors import (
    AuthError,
    InvalidRequestError,
    NotFoundError,
    NotSupportedError,
    ReadyTimeoutError,
    UnavailableError,
    translate,
)
from zeish._exec import AsyncExec, ExecDefaults
from zeish._files import AsyncFiles
from zeish._transport import call
from zeish.cloud.control.v1 import internet_policy_pb2 as ipb
from zeish.sandbox.control.v1 import control_pb2 as cpb

if TYPE_CHECKING:
    from zeish._client import AsyncZeish

# Refresh the data-plane token this long before it expires (same as the TS provider).
_ACCESS_SKEW = 30.0
_TERMINAL = {"failed", "destroying", "destroyed"}
EPHEMERAL_LABEL = "zeish.dev/ephemeral"
TTL_LABEL = "zeish.dev/ttl-seconds"
_LOGGER = logging.getLogger(__name__)


# -- models ----------------------------------------------------------------------------


@dataclass(frozen=True)
class SandboxInfo:
    id: str
    name: str
    status: str  # "creating" | "starting" | "running" | ... (SandboxState, lower-case)
    template_id: str
    region: str
    labels: dict[str, str]
    cpu: int
    memory_mb: int
    created_at: str
    last_error: str

    @classmethod
    def from_proto(cls, s: cpb.Sandbox) -> SandboxInfo:
        return cls(
            id=s.id,
            name=s.name,
            status=_state(s.status, s.status_raw),
            template_id=s.template_id,
            region=s.region,
            labels=dict(s.labels),
            cpu=s.cpu_cores,
            memory_mb=s.memory_mb,
            created_at=s.created_at,
            last_error=s.last_error,
        )


@dataclass(frozen=True)
class SnapshotInfo:
    id: str
    sandbox_id: str
    name: str
    status: str  # "pending" | "ready" | "deleted"
    created_at: str

    @classmethod
    def from_proto(cls, s: cpb.Snapshot) -> SnapshotInfo:
        return cls(s.id, s.sandbox_id, s.display_name, s.status, s.created_at)


@dataclass(frozen=True)
class TemplateSource:
    id: str


@dataclass(frozen=True)
class SnapshotSource:
    id: str


Source = TemplateSource | SnapshotSource


@dataclass(frozen=True)
class InternetPolicy:
    """Sandbox egress rule. ``None`` (instead of a policy) inherits template/org rules."""

    mode: Literal["allow-all", "allow-list", "block-list"]
    destinations: tuple[str, ...] = ()

    @classmethod
    def allow_all(cls) -> InternetPolicy:
        return cls("allow-all")

    @classmethod
    def deny_all(cls) -> InternetPolicy:
        return cls("allow-list")

    @classmethod
    def allow_only(cls, hostnames: list[str] | tuple[str, ...]) -> InternetPolicy:
        """Exact DNS hostnames only: the egress proxy rejects wildcards and IP literals."""
        return cls("allow-list", tuple(hostnames))

    def to_json(self) -> str:
        return json.dumps({"mode": self.mode, "destinations": list(self.destinations)})


def _state(value: int, raw: str) -> str:
    name = cpb.SandboxState.Name(value) if value in cpb.SandboxState.values() else ""
    return name.removeprefix("SANDBOX_STATE_").lower() or (raw or "unknown").lower()


def _parse_time(value: str) -> float:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


# -- data-plane session ------------------------------------------------------------------


class _DataAccess:
    """Caches the sandbox's data-plane grant and runs calls with auth refresh + retries."""

    def __init__(self, client: AsyncZeish, sandbox_id: str) -> None:
        self._client = client
        self._sandbox_id = sandbox_id
        self._grant: tuple[str, str, float] | None = None  # url, token, expires_at
        self._lock = asyncio.Lock()

    async def grant(self, *, force: bool = False) -> tuple[Any, dict[str, str]]:
        async with self._lock:
            if force or self._grant is None or self._grant[2] - time.time() < _ACCESS_SKEW:
                resp = await self._client._control(
                    "get_sandbox_access",
                    cpb.GetSandboxAccessRequest(id=self._sandbox_id),
                    idempotent=True,
                )
                self._grant = (resp.sandbox_rpc_url, resp.token, _parse_time(resp.expires_at))
            url, token, _ = self._grant
        return self._client._backend.data_plane(url), {"authorization": f"Bearer {token}"}

    async def unary(
        self,
        service: Literal["exec", "data"],
        method: str,
        request: Any,
        *,
        idempotent: bool,
        rpc_timeout: float | None = None,
    ) -> Any:
        opts = self._client.options
        timeout_ms = int((rpc_timeout or opts.request_timeout) * 1000)
        for attempt in (0, 1):
            plane, headers = await self.grant(force=attempt == 1)
            fn = getattr(getattr(plane, service), method)
            try:
                return await call(
                    lambda fn=fn, headers=headers: fn(
                        request, headers=headers, timeout_ms=timeout_ms
                    ),
                    opts,
                    idempotent=idempotent,
                    context=f"{service}.{method}",
                )
            except AuthError:
                if attempt == 1:
                    raise
        raise AssertionError("unreachable")

    async def server_stream(
        self, service: Literal["exec", "data"], method: str, request: Any
    ) -> AsyncIterator[Any]:
        """Server stream. Refreshes auth once if rejected before the first message; never
        retries otherwise (a re-sent Run would start the command twice)."""
        for attempt in (0, 1):
            plane, headers = await self.grant(force=attempt == 1)
            fn = getattr(getattr(plane, service), method)
            got_any = False
            try:
                async for msg in fn(request, headers=headers):
                    got_any = True
                    yield msg
                return
            except ConnectError as err:
                zerr = translate(err, f"{service}.{method}")
                if isinstance(zerr, AuthError) and not got_any and attempt == 0:
                    continue
                raise zerr from err

    async def client_stream(
        self,
        service: Literal["exec", "data"],
        method: str,
        requests: Callable[[], AsyncIterator[Any]],
    ) -> Any:
        for attempt in (0, 1):
            plane, headers = await self.grant(force=attempt == 1)
            fn = getattr(getattr(plane, service), method)
            try:
                return await fn(requests(), headers=headers)
            except ConnectError as err:
                zerr = translate(err, f"{service}.{method}")
                if isinstance(zerr, AuthError) and attempt == 0:
                    continue
                raise zerr from err
        raise AssertionError("unreachable")


# -- sandbox -------------------------------------------------------------------------------


class AsyncSandbox:
    """A sandbox handle. ``async with`` destroys it on exit."""

    def __init__(self, client: AsyncZeish, proto: cpb.Sandbox) -> None:
        self._client = client
        self._proto = proto
        self._access = _DataAccess(client, proto.id)
        self.exec = AsyncExec(self._access, ExecDefaults())
        self.files = AsyncFiles(self._access)

    @property
    def id(self) -> str:
        return self._proto.id

    @property
    def info(self) -> SandboxInfo:
        return SandboxInfo.from_proto(self._proto)

    @property
    def proto(self) -> cpb.Sandbox:
        return self._proto

    def __repr__(self) -> str:
        return f"<Sandbox {self.id} {self.info.status}>"

    async def __aenter__(self) -> AsyncSandbox:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.destroy()

    async def refresh(self) -> SandboxInfo:
        resp = await self._client._control(
            "get_sandbox", cpb.GetSandboxRequest(id=self.id), idempotent=True
        )
        self._proto = resp.sandbox
        return self.info

    async def wait_ready(self, timeout: float | None = None) -> AsyncSandbox:  # noqa: ASYNC109
        """Wait until the sandbox is running and its guest agent runs a successful exec."""
        budget = self._client.options.ready_timeout if timeout is None else timeout
        pending = f"sandbox {self.id} control plane"

        async def probe_until_ready() -> AsyncSandbox:
            nonlocal pending
            delay = 0.1
            while (status := self.info.status) != "running":
                if status in _TERMINAL:
                    raise InvalidRequestError(
                        f"sandbox {self.id} is {status}: "
                        f"{self.info.last_error or 'no error reported'}",
                        code="failed_precondition",
                    )
                pending = f"sandbox {self.id} stuck in {status}"
                await asyncio.sleep(delay)
                delay = min(delay * 2, 2.0)
                await self.refresh()

            pending = f"sandbox {self.id} data plane"
            delay = 0.1
            while True:
                try:
                    await self._access.grant(force=True)
                    probe = await self.exec.run(["true"])
                    if probe.ok:
                        return self
                    detail = f"probe {probe.state} (exit {probe.exit_code})"
                except (UnavailableError, InvalidRequestError, NotFoundError) as err:
                    # "no live runtime" and proxyd 404/503 until routes converge.
                    detail = str(err)
                pending = f"sandbox {self.id} data plane: {detail}"
                await asyncio.sleep(delay)
                delay = min(delay * 2, 2.0)

        task = asyncio.create_task(probe_until_ready())
        try:
            done, _ = await asyncio.wait({task}, timeout=budget)
            if done:
                return task.result()
            raise ReadyTimeoutError(f"timed out waiting: {pending}")
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _ready_or_destroy(self) -> AsyncSandbox:
        """Wait on a newly created sandbox and clean it up on failure."""
        try:
            return await self.wait_ready()
        except BaseException:
            try:
                await asyncio.shield(self.destroy())
            except Exception as cleanup_error:
                _LOGGER.warning(
                    "Could not delete sandbox %s after readiness failed: %s", self.id, cleanup_error
                )
            raise

    async def _sleep_until(self, deadline: float, delay: float, what: str) -> None:
        if time.monotonic() + delay > deadline:
            raise ReadyTimeoutError(f"timed out waiting: {what}")
        await asyncio.sleep(delay)

    async def destroy(self) -> None:
        """Delete the sandbox. Deleting one that's already gone is not an error."""
        try:
            await self._client._control(
                "delete_sandbox",
                cpb.DeleteSandboxRequest(id=self.id),
                idempotent=True,
                extra_headers=_idempotency_headers(),
            )
        except NotFoundError:
            pass
        self._client._forget(self.id)

    async def _lifecycle(self, method: str, request_cls: Any) -> SandboxInfo:
        resp = await self._client._control(method, request_cls(id=self.id), idempotent=True)
        self._proto = resp.sandbox
        return self.info

    async def stop(self) -> SandboxInfo:
        return await self._lifecycle("stop_sandbox", cpb.StopSandboxRequest)

    async def start(self) -> SandboxInfo:
        return await self._lifecycle("start_sandbox", cpb.StartSandboxRequest)

    async def pause(self) -> SandboxInfo:
        return await self._lifecycle("pause_sandbox", cpb.PauseSandboxRequest)

    async def resume(self) -> SandboxInfo:
        return await self._lifecycle("resume_sandbox", cpb.ResumeSandboxRequest)

    async def snapshot(  # noqa: ASYNC109 - timeout bounds the server-side snapshot operation.
        self,
        name: str | None = None,
        *,
        wait: bool = True,
        timeout: float = 900,  # noqa: ASYNC109
    ) -> SnapshotInfo:
        """Snapshot the running sandbox (it keeps running afterwards)."""
        headers = _idempotency_headers()
        resp = await self._client._control(
            "create_snapshot",
            cpb.CreateSnapshotRequest(
                id=self.id, display_name=name or f"snap-{uuid.uuid4().hex[:8]}"
            ),
            idempotent=bool(headers),
            timeout=timeout,
            extra_headers=headers,
        )
        snap = SnapshotInfo.from_proto(resp.snapshot)
        deadline = time.monotonic() + timeout
        while wait and snap.status == "pending":
            await self._sleep_until(deadline, 1.0, f"snapshot {snap.id} pending")
            snap = next((s for s in await self.snapshots() if s.id == snap.id), snap)
        return snap

    async def snapshots(self) -> list[SnapshotInfo]:
        resp = await self._client._control(
            "list_snapshots", cpb.ListSnapshotsRequest(id=self.id), idempotent=True
        )
        return [SnapshotInfo.from_proto(s) for s in resp.snapshots]

    async def delete_snapshot(self, snapshot_id: str) -> None:
        await self._client._control(
            "delete_snapshot",
            cpb.DeleteSnapshotRequest(id=self.id, snapshot_id=snapshot_id),
            idempotent=True,
        )

    async def clone(self, name: str | None = None, *, wait: bool = True) -> AsyncSandbox:
        """Copy this sandbox (memory and disk) into a new one."""
        headers = _idempotency_headers()
        resp = await self._client._control(
            "clone_sandbox",
            cpb.CloneSandboxRequest(
                id=self.id, name=name or f"{self.info.name}-clone-{uuid.uuid4().hex[:6]}"
            ),
            idempotent=bool(headers),
            timeout=self._client.options.ready_timeout,
            extra_headers=headers,
        )
        sb = self._client._track(AsyncSandbox(self._client, resp.sandbox))
        return await sb._ready_or_destroy() if wait else sb

    fork = clone

    async def set_internet_policy(self, policy: InternetPolicy | None) -> None:
        """Set this sandbox's egress rule; ``None`` inherits the template/org rule."""
        await self._client._control(
            "update_sandbox_policy",
            ipb.InternetPolicyRequest(
                sandbox_id=self.id, json=policy.to_json() if policy else "null"
            ),
            idempotent=True,
            service="policies",
            extra_headers=_idempotency_headers(),
        )


# -- collection API ----------------------------------------------------------------------


class AsyncSandboxes:
    """``client.sandboxes``."""

    def __init__(self, client: AsyncZeish) -> None:
        self._client = client

    async def create(
        self,
        *,
        template: str | None = None,
        source: Source | None = None,
        name: str | None = None,
        region: str | None = None,
        cpu: int | None = None,
        memory_mb: int | None = None,
        labels: Mapping[str, str] | None = None,
        internet: InternetPolicy | None = None,
        ephemeral: bool = False,
        ttl: int | None = None,
        idempotency_key: str | None = None,
        allow_queue: bool = False,
        wait: bool = True,
    ) -> AsyncSandbox:
        """Create one sandbox from a template (``template=`` or ``source=TemplateSource``).

        ``ephemeral``/``ttl``: HOOK(P1-2). Sent as labels today, and this client destroys
        ephemeral sandboxes when it closes; the server enforces both once P1-2 lands.
        """
        source = _resolve_source(template, source)
        if internet is not None:
            raise NotSupportedError(
                "create-time internet policy is unavailable; refusing to start a sandbox "
                "before its requested egress policy can be enforced"
            )
        # P1-5 sends the key in the Idempotency-Key header.
        key = idempotency_key or str(uuid.uuid4())
        req = self._create_request(
            source=source,
            name=name or f"sb-{uuid.uuid4().hex[:10]}",
            region=region,
            cpu=cpu,
            memory_mb=memory_mb,
            labels=labels,
            ephemeral=ephemeral,
            ttl=ttl,
            allow_queue=allow_queue,
        )
        resp = await self._client._control(
            "create_sandbox",
            req,
            idempotent=bool(_idempotency_headers(key)),
            timeout=self._client.options.ready_timeout,
            extra_headers=_idempotency_headers(key),
        )
        sb = self._client._track(AsyncSandbox(self._client, resp.sandbox), ephemeral=ephemeral)
        return await sb._ready_or_destroy() if wait else sb

    async def create_many(self, count: int, **kwargs: Any) -> list[AsyncSandbox]:
        """Create ``count`` identical sandboxes (a GRPO group); all or nothing.

        Uses the P1-4 server group request when the generated proto includes it.
        Older generated clients use parallel creates. Capability detection is
        local and deterministic: a server/RPC error is never retried as N creates.
        """
        if count < 1 or count > 64:
            raise ValueError("count must be between 1 and 64")
        name = kwargs.pop("name", None) or f"grp-{uuid.uuid4().hex[:8]}"
        if _has_field(cpb.CreateSandboxRequest, "count") and _has_field(
            cpb.CreateSandboxResponse, "sandboxes"
        ):
            return await self._create_group(count=count, name=name, **kwargs)
        group_key = kwargs.pop("idempotency_key", None)
        made: list[AsyncSandbox] = []

        async def create_member(index: int) -> AsyncSandbox:
            sb = await self.create(
                name=f"{name}-{index}",
                idempotency_key=f"{group_key}:{index}" if group_key else None,
                **kwargs,
            )
            made.append(sb)
            return sb

        tasks = [asyncio.create_task(create_member(index)) for index in range(count)]

        async def cleanup() -> None:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.gather(*(sb.destroy() for sb in made), return_exceptions=True)

        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.CancelledError:
            await asyncio.shield(cleanup())
            raise
        failed = [r for r in results if isinstance(r, BaseException)]
        if failed:
            await asyncio.shield(cleanup())
            raise failed[0]
        return [r for r in results if isinstance(r, AsyncSandbox)]

    async def _create_group(self, *, count: int, name: str, **kwargs: Any) -> list[AsyncSandbox]:
        source = _resolve_source(kwargs.pop("template", None), kwargs.pop("source", None))
        wait = kwargs.pop("wait", True)
        key = kwargs.pop("idempotency_key", None) or str(uuid.uuid4())
        allow_queue = kwargs.pop("allow_queue", False)
        req = self._create_request(
            source=source,
            name=name,
            region=kwargs.pop("region", None),
            cpu=kwargs.pop("cpu", None),
            memory_mb=kwargs.pop("memory_mb", None),
            labels=kwargs.pop("labels", None),
            ephemeral=kwargs.pop("ephemeral", False),
            ttl=kwargs.pop("ttl", None),
            count=count,
            allow_queue=allow_queue,
        )
        internet = kwargs.pop("internet", None)
        if internet is not None:
            raise NotSupportedError(
                "create-time internet policy is unavailable; refusing to start a group "
                "before its requested egress policy can be enforced"
            )
        if kwargs:
            raise TypeError(f"unexpected create options: {', '.join(sorted(kwargs))}")
        response = await self._client._control(
            "create_sandbox",
            req,
            idempotent=bool(_idempotency_headers(key)),
            timeout=self._client.options.ready_timeout,
            extra_headers=_idempotency_headers(key),
        )
        protos = list(response.sandboxes)
        if not protos and response.sandbox.id:
            protos = [response.sandbox]
        sandboxes = [
            self._client._track(
                AsyncSandbox(self._client, proto),
                ephemeral=req.labels.get(EPHEMERAL_LABEL) == "true",
            )
            for proto in protos
        ]
        if len(sandboxes) != count:
            await asyncio.gather(
                *(asyncio.shield(sb.destroy()) for sb in sandboxes), return_exceptions=True
            )
            raise UnavailableError(
                f"CreateSandbox returned {len(sandboxes)} members for a requested group of {count}"
            )
        try:
            if wait:
                ready_results = await asyncio.gather(
                    *(sb.wait_ready() for sb in sandboxes), return_exceptions=True
                )
                ready_failures = [r for r in ready_results if isinstance(r, BaseException)]
                if ready_failures:
                    raise ready_failures[0]
            return sandboxes
        except BaseException:
            await asyncio.gather(
                *(asyncio.shield(sb.destroy()) for sb in sandboxes), return_exceptions=True
            )
            raise

    @staticmethod
    def _create_request(
        *,
        source: Source,
        name: str,
        region: str | None,
        cpu: int | None,
        memory_mb: int | None,
        labels: Mapping[str, str] | None,
        ephemeral: bool,
        ttl: int | None,
        count: int | None = None,
        allow_queue: bool = False,
    ) -> cpb.CreateSandboxRequest:
        all_labels = dict(labels or {})
        if ephemeral:
            all_labels[EPHEMERAL_LABEL] = "true"
        if ttl:
            all_labels[TTL_LABEL] = str(int(ttl))
        req = cpb.CreateSandboxRequest(
            name=name,
            template_id=source.id if isinstance(source, TemplateSource) else "",
            region=region or "",
            cpu=cpu or 0,
            memory=memory_mb or 0,
            labels=all_labels,
        )
        if isinstance(source, SnapshotSource):
            if not _has_field(cpb.CreateSandboxRequest, "source"):
                raise NotSupportedError(
                    "creating from a snapshot needs P1-4 CreateSandboxRequest.source"
                )
            req.source.snapshot_id = source.id
        if count is not None:
            if not _has_field(cpb.CreateSandboxRequest, "count"):
                raise NotSupportedError("group create needs P1-4 CreateSandboxRequest.count")
            req.count = count
        if _has_field(cpb.CreateSandboxRequest, "allow_queue"):
            req.allow_queue = allow_queue
        elif allow_queue:
            raise NotSupportedError("queue admission needs P1-5 CreateSandboxRequest.allow_queue")
        return req

    async def get(self, sandbox_id: str, *, wait: bool = False) -> AsyncSandbox:
        resp = await self._client._control(
            "get_sandbox", cpb.GetSandboxRequest(id=sandbox_id), idempotent=True
        )
        sb = AsyncSandbox(self._client, resp.sandbox)
        return await sb.wait_ready() if wait else sb

    async def list(self, *, limit: int = 100) -> list[SandboxInfo]:
        out: list[SandboxInfo] = []
        cursor = ""
        while True:
            resp = await self._client._control(
                "list_sandboxes",
                cpb.ListSandboxesRequest(limit=min(limit - len(out), 100), cursor=cursor),
                idempotent=True,
            )
            out.extend(SandboxInfo.from_proto(s) for s in resp.sandboxes)
            cursor = resp.next_cursor
            if not cursor or len(out) >= limit:
                return out


def _resolve_source(template: str | None, source: Source | None) -> Source:
    if template and source:
        raise ValueError("pass template= or source=, not both")
    if template:
        return TemplateSource(template)
    if source is None:
        raise ValueError("a template is required: create(template='<template id>')")
    return source


def _has_field(message_type: type, name: str) -> bool:
    """Inspect the generated proto, never infer support from a failed RPC."""
    return name in message_type.DESCRIPTOR.fields_by_name


def _idempotency_headers(key: str | None = None) -> dict[str, str]:
    """Send mutation keys after the P1-5 admission proto is generated."""
    if not _has_field(cpb.CreateSandboxRequest, "allow_queue"):
        return {}
    return {"Idempotency-Key": key or str(uuid.uuid4())}
