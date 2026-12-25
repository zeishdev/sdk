"""Sandboxes: lifecycle on the control plane, and the per-sandbox data-plane session."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Mapping
from contextlib import aclosing
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from connectrpc.errors import ConnectError

from zeish._desktop import AsyncDesktop
from zeish._errors import (
    AuthError,
    InvalidRequestError,
    NotFoundError,
    NotSupportedError,
    ReadyTimeoutError,
    UnavailableError,
    ZeishError,
    translate,
)
from zeish._exec import AsyncExec, ExecDefaults
from zeish._files import AsyncArtifacts, AsyncFiles
from zeish._spec import (
    ACCESS_SKEW,
    DEFAULT_TTL_SECONDS,
    EPHEMERAL_LABEL,
    MAX_GROUP_SIZE,
    MAX_TTL_SECONDS,
    READY_POLL_INITIAL,
    READY_POLL_MAX,
    READY_POLL_STEADY,
    SNAPSHOT_TIMEOUT,
    START_WAIT_SECONDS,
    TERMINAL_STATES,
    TTL_LABEL,
)
from zeish._transport import call
from zeish.cloud.control.v1 import internet_policy_pb2 as ipb
from zeish.events.v1 import events_pb2 as evpb
from zeish.sandbox.control.v1 import control_pb2 as cpb
from zeish.sandbox.exec.v1 import exec_pb2 as epb

if TYPE_CHECKING:
    from zeish._client import AsyncZeish

_LOGGER = logging.getLogger(__name__)
_UNSET: Any = object()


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
    guest_os: str = ""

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
            guest_os=s.guest_os,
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
class LogEntry:
    timestamp: str
    service: str
    message: str


@dataclass(frozen=True)
class LogRecord:
    """One stored log line from ``query_logs``."""

    id: str
    timestamp: str
    source: str  # app or console
    stream: str  # stdout, stderr or console
    level: str
    message: str
    attributes: dict[str, str]


@dataclass(frozen=True)
class LogPage:
    records: list[LogRecord]
    next_cursor: str  # empty when there are no more records
    backend: str
    start: str
    end: str
    histogram: list[dict[str, Any]]
    facets: dict[str, dict[str, int]]


@dataclass(frozen=True)
class TunnelAccess:
    ws_url: str
    token: str
    expires_at: str


@dataclass(frozen=True)
class DesktopAccess:
    token: str
    expires_at: str
    desktop_rpc_url: str
    vnc_url: str
    cdp_url: str
    display: str


@dataclass(frozen=True)
class DesktopFork:
    token: str
    expires_at: str
    desktop_rpc_url: str
    desktop_session_base_url: str
    scope: str
    owner_token: str
    hint: str
    display: str = ""


@dataclass(frozen=True)
class RuntimeEvent:
    """A live event from ``sandbox.watch_events`` (execution, desktop and lifecycle events)."""

    kind: str  # for example "execution_started" or "sandbox_stopped"
    sandbox_id: str
    runtime_id: str
    operation_id: str
    timestamp_ms: int
    trace_id: str
    display: str
    message: str
    attributes: dict[str, str]


@dataclass(frozen=True)
class SandboxEvent:
    id: str
    type: str
    status: str
    source: str
    timestamp: str
    message: str


@dataclass(frozen=True)
class PreviewCode:
    url: str
    handoff_url: str
    base_url: str
    code: str
    expires_at: str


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

    def __init__(self, client: AsyncZeish, sandbox_id: str, guest_os: str) -> None:
        self._client = client
        self._sandbox_id = sandbox_id
        # An older server does not name the system.
        self.is_linux = guest_os in ("", "linux")
        # url, token, expires_at per kind: the desktop surface only accepts its own
        # ``desktop:session`` credential, served from its own URL.
        self._grants: dict[str, tuple[str, str, float]] = {}
        self._lock = asyncio.Lock()

    def require_linux(self, feature: str) -> None:
        """For calls that run Linux programs in the sandbox."""
        if not self.is_linux:
            raise NotSupportedError(f"{feature} only available on Linux sandboxes")

    async def grant(
        self, *, force: bool = False, desktop: bool = False
    ) -> tuple[Any, dict[str, str]]:
        kind = "desktop" if desktop else "sandbox"
        async with self._lock:
            grant = self._grants.get(kind)
            if force or grant is None or grant[2] - time.time() < ACCESS_SKEW:
                if desktop:
                    resp = await self._client._control(
                        "create_desktop_access",
                        cpb.CreateDesktopAccessRequest(id=self._sandbox_id),
                    )
                    url = resp.desktop_rpc_url
                else:
                    resp = await self._client._control(
                        "get_sandbox_access",
                        cpb.GetSandboxAccessRequest(id=self._sandbox_id),
                    )
                    url = resp.sandbox_rpc_url
                grant = (url, resp.token, _parse_time(resp.expires_at))
                self._grants[kind] = grant
            url, token, _ = grant
        return self._client._backend.data_plane(url), {"authorization": f"Bearer {token}"}

    async def wait_for_start(self) -> cpb.Sandbox | None:
        """Asks the server to answer when the sandbox runs, and keeps the grant it sends.
        ``None`` from an older server, which answers at once."""
        async with self._lock:
            resp = await self._client._control(
                "get_sandbox_access",
                cpb.GetSandboxAccessRequest(id=self._sandbox_id, wait_seconds=START_WAIT_SECONDS),
            )
            if not resp.HasField("sandbox"):
                return None
            self._grants["sandbox"] = (
                resp.sandbox_rpc_url,
                resp.token,
                _parse_time(resp.expires_at),
            )
            return resp.sandbox

    async def unary(
        self,
        service: Literal["exec", "data", "events", "desktop"],
        method: str,
        request: Any,
        *,
        retry: bool = True,
        rpc_timeout: float | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        opts = self._client.options
        timeout_ms = int((rpc_timeout or opts.request_timeout) * 1000)
        for attempt in (0, 1):
            plane, headers = await self.grant(force=attempt == 1, desktop=service == "desktop")
            headers = {**headers, **(extra_headers or {})}
            fn = getattr(getattr(plane, service), method)
            try:
                return await call(
                    lambda fn=fn, headers=headers: fn(
                        request, headers=headers, timeout_ms=timeout_ms
                    ),
                    opts,
                    context=f"{service}.{method}",
                    retry=retry,
                )
            except AuthError:
                if attempt == 1:
                    raise
        raise AssertionError("unreachable")

    async def server_stream(
        self, service: Literal["exec", "data", "events", "desktop"], method: str, request: Any
    ) -> AsyncGenerator[Any, None]:
        """Server stream. Refreshes auth once if rejected before the first message; never
        retries otherwise (a re-sent Run would start the command twice).

        Use ``aclosing`` around a stream that may not be read to its end. One that is left
        open is closed only while the event loop stops, which prints a traceback."""
        for attempt in (0, 1):
            plane, headers = await self.grant(force=attempt == 1)
            fn = getattr(getattr(plane, service), method)
            got_any = False
            try:
                async with aclosing(fn(request, headers=headers)) as msgs:
                    async for msg in msgs:
                        got_any = True
                        yield msg
                return
            except ConnectError as err:
                zerr = translate(err, f"{service}.{method}")
                if isinstance(zerr, AuthError) and not got_any and attempt == 0:
                    continue
                raise zerr from err

    async def bidi_stream(
        self,
        service: Literal["exec", "data", "events", "desktop"],
        method: str,
        requests: AsyncIterator[Any],
    ) -> AsyncGenerator[Any, None]:
        """Bidirectional stream. Never retried or re-authenticated: the request stream
        cannot be replayed."""
        plane, headers = await self.grant()
        fn = getattr(getattr(plane, service), method)
        try:
            async with aclosing(fn(requests, headers=headers)) as msgs:
                async for msg in msgs:
                    yield msg
        except ConnectError as err:
            raise translate(err, f"{service}.{method}") from err

    async def client_stream(
        self,
        service: Literal["exec", "data", "events", "desktop"],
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
        self._access = _DataAccess(client, proto.id, proto.guest_os)
        self.exec = AsyncExec(self._access, ExecDefaults())
        self.files = AsyncFiles(self._access)
        self.desktop = AsyncDesktop(self._access)
        self.artifacts = AsyncArtifacts(self._access)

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
        resp = await self._client._control("get_sandbox", cpb.GetSandboxRequest(id=self.id))
        self._proto = resp.sandbox
        return self.info

    async def wait_ready(self, timeout: float | None = None) -> AsyncSandbox:  # noqa: ASYNC109
        """Wait until the sandbox is running and its guest agent answers."""
        budget = self._client.options.ready_timeout if timeout is None else timeout
        pending = f"sandbox {self.id} control plane"
        steady_until = time.monotonic() + READY_POLL_STEADY
        delay = READY_POLL_INITIAL

        async def pause() -> None:
            nonlocal delay
            await asyncio.sleep(delay)
            if time.monotonic() >= steady_until:
                delay = min(delay * 2, READY_POLL_MAX)

        async def wait_on_server() -> bool:
            """Whether the server waited for the start and sent its access with the answer."""
            try:
                started = await self._access.wait_for_start()
            except (UnavailableError, InvalidRequestError, NotFoundError):
                # It has no machine yet, or did not start. The status says which.
                return False
            if started is None:
                return False
            self._proto = started
            return self.info.status == "running"

        async def probe_until_ready() -> AsyncSandbox:
            nonlocal pending
            pending = f"sandbox {self.id} start"
            # The access from before a restart may name another address.
            fresh = not await wait_on_server()
            while (status := self.info.status) != "running":
                # A stopped sandbox with an error is one whose start was refused.
                refused = status == "stopped" and self.info.last_error
                if status in TERMINAL_STATES or refused:
                    raise InvalidRequestError(
                        f"sandbox {self.id} is {status}: "
                        f"{self.info.last_error or 'no error reported'}",
                        code="failed_precondition",
                    )
                pending = f"sandbox {self.id} stuck in {status}"
                await pause()
                await self.refresh()

            pending = f"sandbox {self.id} data plane"
            while True:
                try:
                    await self._access.grant(force=fresh)
                    fresh = False
                    # Answered by the guest agent. A command would start a process, which
                    # takes Windows more than half a second.
                    await self._access.unary(
                        "exec", "list", epb.ListRequest(running_only=True), retry=False
                    )
                    return self
                except ZeishError as err:
                    # "no live runtime" and proxyd 404/503 until routes converge. A
                    # connection that a proxy closes meanwhile has no class of its own.
                    unclassified = type(err) is ZeishError
                    not_yet = (UnavailableError, InvalidRequestError, NotFoundError)
                    if not unclassified and not isinstance(err, not_yet):
                        raise
                    detail = str(err)
                pending = f"sandbox {self.id} data plane: {detail}"
                await pause()
                fresh = fresh or time.monotonic() >= steady_until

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
            )
        except NotFoundError:
            pass
        self._client._forget(self.id)

    async def _lifecycle(self, method: str, request_cls: Any) -> SandboxInfo:
        resp = await self._client._control(method, request_cls(id=self.id))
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
        timeout: float = SNAPSHOT_TIMEOUT,  # noqa: ASYNC109
    ) -> SnapshotInfo:
        """Snapshot the running sandbox (it keeps running afterwards)."""
        resp = await self._client._control(
            "create_snapshot",
            cpb.CreateSnapshotRequest(
                id=self.id, display_name=name or f"snap-{uuid.uuid4().hex[:8]}"
            ),
            timeout=timeout,
        )
        snap = SnapshotInfo.from_proto(resp.snapshot)
        deadline = time.monotonic() + timeout
        while wait and snap.status == "pending":
            await self._sleep_until(deadline, 1.0, f"snapshot {snap.id} pending")
            snap = next((s for s in await self.snapshots() if s.id == snap.id), snap)
        return snap

    async def snapshots(self) -> list[SnapshotInfo]:
        resp = await self._client._control("list_snapshots", cpb.ListSnapshotsRequest(id=self.id))
        return [SnapshotInfo.from_proto(s) for s in resp.snapshots]

    async def delete_snapshot(self, snapshot_id: str) -> None:
        await self._client._control(
            "delete_snapshot",
            cpb.DeleteSnapshotRequest(id=self.id, snapshot_id=snapshot_id),
        )

    async def kill(self) -> SandboxInfo:
        """Force-stop the sandbox without a graceful shutdown."""
        return await self._lifecycle("kill_sandbox", cpb.KillSandboxRequest)

    async def terminal_url(self) -> str:
        """Short-lived browser terminal URL (empty when unavailable)."""
        resp = await self._client._control(
            "get_terminal_url", cpb.GetTerminalUrlRequest(id=self.id)
        )
        return resp.url

    async def preview_code(self, port: int, *, path: str = "", ttl_seconds: int = 0) -> PreviewCode:
        """Mint a preview URL for a port served inside the sandbox."""
        resp = await self._client._control(
            "create_preview_code",
            cpb.CreatePreviewCodeRequest(id=self.id, port=port, path=path, ttl_seconds=ttl_seconds),
        )
        return PreviewCode(resp.url, resp.handoff_url, resp.base_url, resp.code, resp.expires_at)

    async def share_port(self, port: int, policy: str) -> SandboxInfo:
        """Set who can reach a port: ``"org"`` or ``"public"``."""
        resp = await self._client._control(
            "share_port",
            cpb.SharePortRequest(id=self.id, port=port, policy=policy),
        )
        self._proto = resp.sandbox
        return self.info

    async def update(
        self,
        *,
        name: str | None = None,
        template_id: str | None = None,
        region: str | None = None,
        cpu: int | None = None,
        memory: int | None = None,
        network_id: str | None = _UNSET,
        volume_ids: list[str] | None = None,
        labels: dict[str, str] | None = None,
        allow_machine_replacement: bool = False,
    ) -> SandboxInfo:
        """Change the given settings. ``network_id=None`` detaches the network; ``volume_ids``
        and ``labels`` replace the current sets (an empty value clears them).

        A new template, cpu, memory or network needs a new machine and is refused unless
        ``allow_machine_replacement`` is set. Everything outside attached volumes is then lost:
        files, installed packages and running processes."""
        request = cpb.UpdateSandboxRequest(
            id=self.id,
            name=name or "",
            template_id=template_id or "",
            region=region or "",
            cpu=cpu or 0,
            memory=memory or 0,
            allow_machine_replacement=allow_machine_replacement,
        )
        changed = any(v is not None for v in (name, template_id, region, cpu, memory))
        if network_id is not _UNSET:
            changed = True
            if network_id is None:
                request.clear_network_id = True
            else:
                request.network_id = network_id
        if volume_ids is not None:
            changed = True
            request.volume_ids.extend(volume_ids)
            request.set_volume_ids = True
        if labels is not None:
            changed = True
            request.labels.update(labels)
            request.set_labels = True
        if not changed:
            raise ValueError("nothing to update; pass at least one field")
        resp = await self._client._control("update_sandbox", request)
        self._proto = resp.sandbox
        return self.info

    async def sync_ssh_keys(self) -> SandboxInfo:
        """Add your SSH keys and those of its creator to the running sandbox, and remove keys
        deleted from an account in your organization. Its machine and files stay."""
        resp = await self._client._control("sync_ssh_keys", cpb.SyncSshKeysRequest(id=self.id))
        self._proto = resp.sandbox
        return self.info

    async def add_port(
        self,
        internal_port: int,
        *,
        external_port: int = 0,
        protocol: str = "tcp",
        access: str = "org",
    ) -> SandboxInfo:
        """Expose a port. ``protocol`` is ``tcp`` or ``udp``; ``access`` is ``org`` or
        ``public``. A zero ``external_port`` lets the platform choose."""
        protocols = {"tcp": cpb.INGRESS_PROTOCOL_TCP, "udp": cpb.INGRESS_PROTOCOL_UDP}
        policies = {
            "org": cpb.INGRESS_ACCESS_POLICY_ORG,
            "public": cpb.INGRESS_ACCESS_POLICY_PUBLIC,
        }
        if protocol not in protocols or access not in policies:
            raise ValueError("protocol is tcp or udp; access is org or public")
        resp = await self._client._control(
            "add_port",
            cpb.AddPortRequest(
                id=self.id,
                internal_port=internal_port,
                external_port=external_port,
                protocol=protocols[protocol],
                access_policy=policies[access],
            ),
        )
        self._proto = resp.sandbox
        return self.info

    async def query_logs(
        self,
        query: str = "",
        *,
        start: str = "",
        end: str = "",
        limit: int = 0,
        ascending: bool = False,
        cursor: str = "",
        histogram_buckets: int = 0,
    ) -> LogPage:
        """Search stored logs. ``query`` takes free text, ``"quoted phrases"``, ``-term`` and
        ``source:``/``stream:``/``level:`` filters. ``start`` and ``end`` are RFC 3339; pass the
        previous page's ``next_cursor`` as ``cursor`` for the next page."""
        resp = await self._client._control(
            "query_logs",
            cpb.QueryLogsRequest(
                id=self.id,
                query=query,
                start=start,
                end=end,
                limit=limit,
                direction=cpb.LOG_SORT_DIRECTION_ASCENDING
                if ascending
                else cpb.LOG_SORT_DIRECTION_DESCENDING,
                cursor=cursor,
                histogram_buckets=histogram_buckets,
            ),
        )
        return LogPage(
            records=[
                LogRecord(
                    r.id, r.timestamp, r.source, r.stream, r.level, r.message, dict(r.attributes)
                )
                for r in resp.records
            ],
            next_cursor=resp.next_cursor,
            backend=resp.backend,
            start=resp.start,
            end=resp.end,
            histogram=[{"start": b.start, "counts": dict(b.counts)} for b in resp.histogram],
            facets={f.name: {v.value: v.count for v in f.values} for f in resp.facets},
        )

    async def metrics(self, *, start: str = "", end: str = "", step: str = "") -> Any:
        """Resource metrics as decoded JSON. ``start``/``end`` are RFC 3339; ``step`` a
        duration such as ``1m``."""
        resp = await self._client._control(
            "get_metrics",
            cpb.GetMetricsRequest(id=self.id, **{"from": start}, to=end, step=step),
        )
        return json.loads(resp.metrics_json) if resp.metrics_json else None

    async def tunnel_access(self, *, ttl_seconds: int = 0) -> TunnelAccess:
        """A short-lived WebSocket tunnel into the sandbox."""
        resp = await self._client._control(
            "create_tunnel_access",
            cpb.CreateTunnelAccessRequest(id=self.id, ttl_seconds=ttl_seconds),
        )
        return TunnelAccess(resp.ws_url, resp.token, resp.expires_at)

    async def desktop_access(self, display: str = "") -> DesktopAccess:
        """Credentials for the sandbox desktop. ``display`` defaults to ``d1``."""
        resp = await self._client._control(
            "create_desktop_access",
            cpb.CreateDesktopAccessRequest(id=self.id, display=display),
        )
        return DesktopAccess(
            resp.token,
            resp.expires_at,
            resp.desktop_rpc_url,
            resp.vnc_url,
            resp.cdp_url,
            resp.display,
        )

    async def open_desktop_fork(
        self, *, owner_token: str = "", viewport: tuple[int, int] = (0, 0)
    ) -> DesktopFork:
        """Open a forked display. Pass the returned ``owner_token`` to ``close_desktop_fork``."""
        resp = await self._client._control(
            "open_desktop_fork",
            cpb.OpenDesktopForkRequest(
                id=self.id,
                owner_token=owner_token,
                viewport_width=viewport[0],
                viewport_height=viewport[1],
            ),
        )
        return DesktopFork(
            resp.token,
            resp.expires_at,
            resp.desktop_rpc_url,
            resp.desktop_session_base_url,
            resp.scope,
            resp.owner_token,
            resp.hint,
        )

    async def close_desktop_fork(self, display: str, owner_token: str) -> DesktopFork:
        resp = await self._client._control(
            "close_desktop_fork",
            cpb.CloseDesktopForkRequest(id=self.id, display=display, owner_token=owner_token),
        )
        return DesktopFork(
            resp.token,
            resp.expires_at,
            resp.desktop_rpc_url,
            resp.desktop_session_base_url,
            resp.scope,
            resp.owner_token,
            resp.hint,
            resp.display,
        )

    async def logs(self, *, limit: int = 0, service: str = "", source: str = "") -> list[LogEntry]:
        """Machine log tail. ``source`` is ``boot`` (default), ``memory`` or ``app``."""
        resp = await self._client._control(
            "list_logs",
            cpb.ListLogsRequest(id=self.id, limit=limit, service=service, source=source),
        )
        return [LogEntry(e.timestamp, e.service, e.message) for e in resp.entries]

    async def watch_events(self, *, after_cursor: str = "") -> AsyncGenerator[RuntimeEvent, None]:
        """Live events from the sandbox, until the stream ends or the caller stops
        iterating. ``after_cursor`` resumes from a position."""
        req = evpb.WatchEventsRequest(sandbox_id=self.id, after_cursor=after_cursor)
        async with aclosing(self._access.server_stream("events", "watch_events", req)) as resps:
            async for resp in resps:
                e = resp.event
                kind = evpb.EventKind.Name(e.kind).removeprefix("EVENT_KIND_").lower()
                yield RuntimeEvent(
                    kind,
                    e.sandbox_id,
                    e.runtime_id,
                    e.operation_id,
                    e.timestamp_unix_ms,
                    e.trace_id,
                    e.display,
                    e.message,
                    dict(e.attributes),
                )

    async def events(self, *, limit: int = 0) -> list[SandboxEvent]:
        resp = await self._client._control(
            "list_events", cpb.ListEventsRequest(id=self.id, limit=limit)
        )
        return [
            SandboxEvent(e.id, e.type, e.status, e.source, e.timestamp, e.message)
            for e in resp.events
        ]

    async def clone(self, name: str | None = None, *, wait: bool = True) -> AsyncSandbox:
        """Copy this sandbox (memory and disk) into a new one."""
        resp = await self._client._control(
            "clone_sandbox",
            cpb.CloneSandboxRequest(
                id=self.id, name=name or f"{self.info.name}-clone-{uuid.uuid4().hex[:6]}"
            ),
            timeout=self._client.options.ready_timeout,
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
            service="policies",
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
        """Create one sandbox from a template or a snapshot.

        An ``ephemeral`` sandbox is destroyed by the server after ``ttl`` seconds
        (default 3600, at most 86400), and by this client when it closes. It can't use
        persistent volumes. ``allow_queue`` queues the create when the organization is
        at its concurrency limit instead of failing.
        """
        source = _resolve_source(template, source)
        if internet is not None:
            raise NotSupportedError(
                "create-time internet policy is unavailable; refusing to start a sandbox "
                "before its requested egress policy can be enforced"
            )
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
            timeout=self._client.options.ready_timeout,
            idempotency_key=idempotency_key,
        )
        sb = self._client._track(AsyncSandbox(self._client, resp.sandbox), ephemeral=ephemeral)
        return await sb._ready_or_destroy() if wait else sb

    async def create_many(self, count: int, **kwargs: Any) -> list[AsyncSandbox]:
        """Create ``count`` identical sandboxes in one server request; all or nothing."""
        if count < 1 or count > MAX_GROUP_SIZE:
            raise ValueError(f"count must be between 1 and {MAX_GROUP_SIZE}")
        name = kwargs.pop("name", None) or f"grp-{uuid.uuid4().hex[:8]}"
        source = _resolve_source(kwargs.pop("template", None), kwargs.pop("source", None))
        wait = kwargs.pop("wait", True)
        key = kwargs.pop("idempotency_key", None)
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
            timeout=self._client.options.ready_timeout,
            idempotency_key=key,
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
        if ttl is not None and not ephemeral:
            raise ValueError("ttl= needs ephemeral=True")
        if ephemeral:
            ttl = DEFAULT_TTL_SECONDS if ttl is None else int(ttl)
            if not 1 <= ttl <= MAX_TTL_SECONDS:
                raise ValueError(f"ttl must be between 1 and {MAX_TTL_SECONDS} seconds")
            all_labels[EPHEMERAL_LABEL] = "true"
            all_labels[TTL_LABEL] = str(ttl)
        req = cpb.CreateSandboxRequest(
            name=name,
            template_id=source.id if isinstance(source, TemplateSource) else "",
            region=region or "",
            cpu=cpu or 0,
            memory=memory_mb or 0,
            labels=all_labels,
            ephemeral=ephemeral,
            ttl_seconds=ttl or 0,
            allow_queue=allow_queue,
        )
        if isinstance(source, SnapshotSource):
            req.source.snapshot_id = source.id
        if count is not None:
            req.count = count
        return req

    async def get(self, sandbox_id: str, *, wait: bool = False) -> AsyncSandbox:
        resp = await self._client._control("get_sandbox", cpb.GetSandboxRequest(id=sandbox_id))
        sb = AsyncSandbox(self._client, resp.sandbox)
        return await sb.wait_ready() if wait else sb

    async def list(self, *, limit: int = 100) -> list[SandboxInfo]:
        out: list[SandboxInfo] = []
        cursor = ""
        while True:
            resp = await self._client._control(
                "list_sandboxes",
                cpb.ListSandboxesRequest(limit=min(limit - len(out), 100), cursor=cursor),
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
