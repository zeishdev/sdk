"""In-process fake of the Zeish control plane and sandboxd, for the conformance suite.

It implements the generated client method shapes (``fn(request, *, headers, timeout_ms)``)
and runs commands with the local ``/bin/sh``, so exec semantics and tar transfers are
exercised for real. Scenarios use ``${ROOT}`` (a temp dir here, a scratch dir in a real
sandbox) for absolute paths. Faults are injected per RPC name.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from connectrpc.code import Code
from connectrpc.errors import ConnectError
from google.protobuf.json_format import ParseDict
from google.protobuf.message import Message
from google.protobuf.struct_pb2 import Value
from zeish._files import _FETCH_WINDOWS, _UNPACK_WINDOWS
from zeish.cloud.control.v1 import audit_pb2 as aupb
from zeish.cloud.control.v1 import auth_pb2 as apb2
from zeish.cloud.control.v1 import billing_pb2 as bpb
from zeish.cloud.control.v1 import files_pb2 as fpb
from zeish.cloud.control.v1 import internet_policy_pb2 as ipb
from zeish.cloud.control.v1 import limits_pb2 as lpb
from zeish.cloud.control.v1 import organizations_pb2 as opb
from zeish.cloud.control.v1 import programmatic_access_pb2 as apb
from zeish.cloud.control.v1 import resources_pb2 as rpb
from zeish.cloud.control.v1 import secrets_pb2 as spb
from zeish.cloud.control.v1 import ssh_keys_pb2 as kpb
from zeish.cloud.control.v1 import support_pb2 as suppb
from zeish.cloud.control.v1 import templates_pb2 as tpb
from zeish.cloud.control.v1 import usage_pb2 as upb
from zeish.cloud.control.v1 import users_pb2 as uspb
from zeish.desktop.v1 import desktop_pb2 as dkpb
from zeish.events.v1 import events_pb2 as evpb
from zeish.sandbox.control.v1 import control_pb2 as cpb
from zeish.sandbox.data.v1 import data_pb2 as dpb
from zeish.sandbox.exec.v1 import exec_pb2 as epb

RUNNING = cpb.SANDBOX_STATE_RUNNING


# bsdtar where there is one, since Windows has that. On macOS it would add ``._`` files
# without COPYFILE_DISABLE.
_WINDOWS_TAR = shutil.which("bsdtar") or "tar"
# What the two cmd.exe lines of the SDK do.
_FETCH_IN_SH = rf"""P=$(printf %s "$ZEISH_PATH" | tr '\\' /); W=$PWD
if [ -d "$P" ]; then
  cd "$P" && {_WINDOWS_TAR} --format=pax "--exclude=$ZEISH_COPY" -cf "$W/$ZEISH_COPY" .
elif [ -e "$P" ]; then cp "$P" "$ZEISH_COPY" && exit 43
else exit 44; fi"""
_UNPACK_IN_SH = rf"""D=$(printf %s "$ZEISH_DIR" | tr '\\' /)
case $D in ?:*) echo "no drives here" >&2; exit 1;; esac
mkdir -p "$D" && {_WINDOWS_TAR} -xPf "$ZEISH_COPY" -C "$ZEISH_ROOT"
"""


class Faults:
    def __init__(self) -> None:
        self._pending: dict[str, list[Code]] = defaultdict(list)
        self.calls: dict[str, int] = defaultdict(int)

    def inject(self, rpc: str, code: str, times: int = 1) -> None:
        self._pending[rpc].extend([Code[code.upper()]] * times)

    def check(self, rpc: str) -> None:
        self.calls[rpc] += 1
        if self._pending.get(rpc):
            code = self._pending[rpc].pop(0)
            raise ConnectError(code, f"injected {code.value} on {rpc}")


def _now(offset: float = 0) -> str:
    now = datetime.now(timezone.utc)  # noqa: UP017 - The SDK supports Python 3.10.
    return (now + timedelta(seconds=offset)).isoformat().replace("+00:00", "Z")


class FakeControl:
    def __init__(self, backend: FakeBackend) -> None:
        self._b = backend

    def _auth(self, rpc: str, headers: Any) -> None:
        self._b.faults.check(rpc)
        if dict(headers or {}).get("x-api-key") != self._b.api_key:
            raise ConnectError(Code.UNAUTHENTICATED, "bad api key")

    def _get(self, sandbox_id: str) -> cpb.Sandbox:
        sb = self._b.sandboxes.get(sandbox_id)
        if sb is None or sb.status == cpb.SANDBOX_STATE_DESTROYED:
            raise ConnectError(Code.NOT_FOUND, f"sandbox {sandbox_id} not found")
        return sb

    async def create_sandbox(self, req: cpb.CreateSandboxRequest, *, headers=None, timeout_ms=None):
        self._auth("create_sandbox", headers)
        key = dict(headers or {}).get("Idempotency-Key")
        if key and key in self._b.replies:
            return self._b.replies[key]
        snapshot_id = req.source.snapshot_id
        if not req.name or not (req.template_id or snapshot_id):
            raise ConnectError(Code.INVALID_ARGUMENT, "name and template_id are required")
        # Same rules as apps/api sandbox provisioning.
        if req.ephemeral != (1 <= req.ttl_seconds <= 86400):
            raise ConnectError(Code.INVALID_ARGUMENT, "ttl_seconds goes with ephemeral")
        source = None
        if snapshot_id:
            snaps = [s for group in self._b.snapshots.values() for s in group]
            source = next((s for s in snaps if s.id == snapshot_id), None)
            if source is None:
                raise ConnectError(Code.NOT_FOUND, f"snapshot {snapshot_id} not found")
        made = []
        for index in range(req.count or 1):
            name = f"{req.name}-{index}" if req.count > 1 else req.name
            sb = self._b.new_sandbox(name, req.template_id, dict(req.labels))
            if source:
                shutil.copytree(
                    self._b.workspace(source.sandbox_id),
                    self._b.workspace(sb.id),
                    dirs_exist_ok=True,
                )
            made.append(sb)
        response = cpb.CreateSandboxResponse(sandbox=made[0], sandboxes=made)
        if key:
            self._b.replies[key] = response
        return response

    async def get_sandbox(self, req, *, headers=None, timeout_ms=None):
        self._auth("get_sandbox", headers)
        sb = self._get(req.id)
        self._b.advance(sb)
        return cpb.GetSandboxResponse(sandbox=sb)

    async def list_sandboxes(self, req, *, headers=None, timeout_ms=None):
        self._auth("list_sandboxes", headers)
        live = [s for s in self._b.sandboxes.values() if s.status != cpb.SANDBOX_STATE_DESTROYED]
        return cpb.ListSandboxesResponse(sandboxes=live)

    async def delete_sandbox(self, req, *, headers=None, timeout_ms=None):
        self._auth("delete_sandbox", headers)
        sb = self._get(req.id)
        sb.status = cpb.SANDBOX_STATE_DESTROYED
        return cpb.DeleteSandboxResponse(sandbox=sb)

    async def clone_sandbox(self, req, *, headers=None, timeout_ms=None):
        self._auth("clone_sandbox", headers)
        src = self._get(req.id)
        sb = self._b.new_sandbox(req.name, src.template_id, dict(src.labels))
        # A clone carries the source's disk: copy its workspace.
        shutil.copytree(self._b.workspace(src.id), self._b.workspace(sb.id), dirs_exist_ok=True)
        return cpb.CloneSandboxResponse(sandbox=sb)

    async def get_sandbox_access(self, req, *, headers=None, timeout_ms=None):
        self._auth("get_sandbox_access", headers)
        sb = self._get(req.id)
        waited = self._b.waits_for_start and req.wait_seconds > 0
        if waited:
            sb.status = RUNNING
        if sb.status != RUNNING:
            raise ConnectError(Code.INVALID_ARGUMENT, "Sandbox has no live runtime")
        token = f"tok-{uuid.uuid4().hex[:8]}"
        self._b.tokens[sb.id] = token
        return cpb.GetSandboxAccessResponse(
            sandbox_rpc_url=f"fake://{sb.id}",
            token=token,
            expires_at=_now(self._b.token_ttl),
            sandbox=sb if waited else None,
        )

    async def create_desktop_access(self, req, *, headers=None, timeout_ms=None):
        self._auth("create_desktop_access", headers)
        self._b.cloud_calls.append(("create_desktop_access", req))
        scripted = self._b.cloud_replies.get("create_desktop_access")
        if scripted is not None:
            return scripted
        # The desktop surface has its own credential, separate from the sandbox grant.
        sb = self._get(req.id)
        token = f"desk-{uuid.uuid4().hex[:8]}"
        self._b.desktop_tokens[sb.id] = token
        return cpb.CreateDesktopAccessResponse(
            token=token,
            expires_at=_now(self._b.token_ttl),
            desktop_rpc_url=f"fake://{sb.id}",
            display=req.display or "d1",
        )

    async def create_snapshot(self, req, *, headers=None, timeout_ms=None):
        self._auth("create_snapshot", headers)
        self._get(req.id)
        snap = cpb.Snapshot(
            id=f"snap-{uuid.uuid4().hex[:8]}",
            sandbox_id=req.id,
            display_name=req.display_name,
            status="pending",
            created_at=_now(),
        )
        self._b.snapshots[req.id].append(snap)
        return cpb.CreateSnapshotResponse(snapshot=snap)

    async def list_snapshots(self, req, *, headers=None, timeout_ms=None):
        self._auth("list_snapshots", headers)
        for s in self._b.snapshots[req.id]:
            s.status = "ready"  # ready on the next look
        return cpb.ListSnapshotsResponse(snapshots=self._b.snapshots[req.id])

    async def delete_snapshot(self, req, *, headers=None, timeout_ms=None):
        self._auth("delete_snapshot", headers)
        self._b.snapshots[req.id] = [
            s for s in self._b.snapshots[req.id] if s.id != req.snapshot_id
        ]
        return cpb.DeleteSnapshotResponse()

    async def kill_sandbox(self, req, *, headers=None, timeout_ms=None):
        self._auth("kill_sandbox", headers)
        sb = self._get(req.id)
        sb.status = cpb.SANDBOX_STATE_STOPPED
        return cpb.KillSandboxResponse(sandbox=sb)

    async def get_terminal_url(self, req, *, headers=None, timeout_ms=None):
        self._auth("get_terminal_url", headers)
        return cpb.GetTerminalUrlResponse(url=f"https://term.fake/{self._get(req.id).id}")

    async def create_preview_code(self, req, *, headers=None, timeout_ms=None):
        self._auth("create_preview_code", headers)
        sb = self._get(req.id)
        return cpb.CreatePreviewCodeResponse(
            url=f"https://{req.port}-{sb.id}.fake{req.path}", code="code-1", expires_at=_now(60)
        )

    async def share_port(self, req, *, headers=None, timeout_ms=None):
        self._auth("share_port", headers)
        return cpb.SharePortResponse(sandbox=self._get(req.id))

    async def list_logs(self, req, *, headers=None, timeout_ms=None):
        self._auth("list_logs", headers)
        self._get(req.id)
        return cpb.ListLogsResponse(
            entries=[cpb.LogEntry(timestamp=_now(), service=req.service or "boot", message="up")]
        )

    def __getattr__(self, method: str):
        # Methods without a behaviour here are recorded and answered from
        # ``backend.cloud_replies``.
        return getattr(FakeService(self._b, cpb.UpdateSandboxResponse), method)

    async def list_events(self, req, *, headers=None, timeout_ms=None):
        self._auth("list_events", headers)
        self._get(req.id)
        return cpb.ListEventsResponse(events=[cpb.SandboxEvent(id="e1", type="state")])


class FakeTemplates:
    def __init__(self, backend: FakeBackend) -> None:
        self._b = backend

    async def get_template(self, req, *, headers=None, timeout_ms=None):
        self._b.faults.check("get_template")
        return tpb.GetTemplateResponse(template=tpb.Template(id=req.id, name=req.id))

    async def list_templates(self, req, *, headers=None, timeout_ms=None):
        return tpb.ListTemplatesResponse(templates=[tpb.Template(id="tmpl-fake", name="fake")])

    def __getattr__(self, method: str):
        # Writes and versions are recorded and answered from ``backend.cloud_replies``.
        return getattr(FakeService(self._b, tpb.CreateTemplateResponse), method)


class FakePolicies:
    def __init__(self, backend: FakeBackend) -> None:
        self._b = backend

    async def update_sandbox_policy(
        self, req: ipb.InternetPolicyRequest, *, headers=None, timeout_ms=None
    ):
        self._b.faults.check("update_sandbox_policy")
        self._b.policy_rules[req.sandbox_id] = req.json
        return ipb.InternetPolicyResponse()

    def __getattr__(self, method: str):
        # Other layers are recorded and answered from ``backend.cloud_replies``.
        return getattr(FakeService(self._b, ipb.InternetPolicyResponse), method)


class FakeService:
    """Any unary RPC of a cloud service: records the request, returns the scripted reply.

    ``backend.replies[method]`` is a response message, or plain JSON for services whose
    response is a single ``json`` Value. Unscripted methods return an empty response.
    """

    def __init__(self, backend: FakeBackend, response: type[Message]) -> None:
        self._b = backend
        self._response = response

    def __getattr__(self, method: str):
        async def call(req: Message, *, headers=None, timeout_ms=None):
            self._b.faults.check(method)
            if dict(headers or {}).get("x-api-key") != self._b.api_key:
                raise ConnectError(Code.UNAUTHENTICATED, "bad api key")
            self._b.cloud_calls.append((method, req))
            reply = self._b.cloud_replies.get(method)
            if isinstance(reply, Message):
                return reply
            if reply is None:
                return self._response()
            return self._response(json=ParseDict(reply, Value()))

        return call


# -- sandboxd --------------------------------------------------------------------------------


class _Execution:
    def __init__(self, exec_id: str, spec: epb.CommandSpec) -> None:
        self.id = exec_id
        self.spec = spec
        self.out = {epb.OUTPUT_STREAM_STDOUT: bytearray(), epb.OUTPUT_STREAM_STDERR: bytearray()}
        self.state = epb.EXECUTION_STATE_RUNNING
        self.exit_code = 0
        self.signal = 0
        self.started_ms = int(time.time() * 1000)
        self.ended_ms = 0
        self.changed = asyncio.Condition()
        self.proc: asyncio.subprocess.Process | None = None
        self.stdin_bytes = 0

    def proto(self) -> epb.Execution:
        return epb.Execution(
            execution_id=self.id,
            state=self.state,
            exit_code=self.exit_code,
            term_signal=self.signal,
            started_at_unix_ms=self.started_ms,
            ended_at_unix_ms=self.ended_ms,
            spec=self.spec,
            stdout_tail=bytes(self.out[1][-4096:]),
            stderr_tail=bytes(self.out[2][-4096:]),
            stdout_bytes=len(self.out[1]),
            stderr_bytes=len(self.out[2]),
        )

    def exited(self, truncated: bool = False) -> epb.ExecEvent:
        return epb.ExecEvent(
            exited=epb.RunExited(
                state=self.state,
                exit_code=self.exit_code,
                term_signal=self.signal,
                ended_at_unix_ms=self.ended_ms,
                output_truncated=truncated,
            )
        )


class FakeExec:
    def __init__(self, backend: FakeBackend, sandbox_id: str) -> None:
        self._b = backend
        self._sid = sandbox_id

    def _auth(self, rpc: str, headers: Any) -> None:
        self._b.faults.check(f"exec.{rpc}")
        if dict(headers or {}).get("authorization") != f"Bearer {self._b.tokens.get(self._sid)}":
            raise ConnectError(Code.UNAUTHENTICATED, "data-plane token rejected")

    async def open_terminal(self, requests, *, headers=None, timeout_ms=None):
        """A scripted PTY: echoes stdin back upper-cased and exits 7 on ``exit``."""
        self._auth("open_terminal", headers)
        async for req in requests:
            self._b.cloud_calls.append(("open_terminal", req))
            kind = req.WhichOneof("payload")
            if kind == "stdin":
                if req.stdin.strip() == b"exit":
                    yield epb.OpenTerminalResponse(exited=epb.RunExited(exit_code=7))
                    return
                yield epb.OpenTerminalResponse(data=req.stdin.upper())

    async def _spawn(self, spec: epb.CommandSpec, keep_stdin: bool) -> _Execution:
        x = _Execution(uuid.uuid4().hex[:12], spec)
        self._b.executions[x.id] = x
        argv = ["/bin/sh", "-c", spec.shell] if spec.shell else list(spec.argv)
        if self._b.sandboxes[self._sid].guest_os == "windows":
            if spec.shell == _FETCH_WINDOWS:
                argv[2] = _FETCH_IN_SH
            elif spec.shell == _UNPACK_WINDOWS:
                argv[2] = _UNPACK_IN_SH
            elif not spec.shell:
                # Linux programs do not exist there.
                argv[0] = f"missing-{argv[0]}"
        cwd = self._b.workspace(self._sid)
        if spec.working_dir:
            cwd = (
                Path(spec.working_dir)
                if spec.working_dir.startswith("/")
                else cwd / spec.working_dir
            )
        try:
            x.proc = await asyncio.create_subprocess_exec(
                *argv,
                cwd=cwd,
                env={**os.environ, "COPYFILE_DISABLE": "1", **dict(spec.env)},
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as err:
            x.state, x.exit_code, x.ended_ms = (
                epb.EXECUTION_STATE_FAILED_TO_START,
                127,
                int(time.time() * 1000),
            )
            x.out[2] += str(err).encode()
            return x
        if spec.stdin:
            x.proc.stdin.write(spec.stdin)
        if not keep_stdin or spec.stdin:
            x.proc.stdin.close()
        asyncio.get_running_loop().create_task(self._pump(x))
        return x

    async def _pump(self, x: _Execution) -> None:
        async def read(stream: asyncio.StreamReader, which: int) -> None:
            while chunk := await stream.read(65536):
                async with x.changed:
                    x.out[which] += chunk
                    x.changed.notify_all()

        assert x.proc is not None
        readers = asyncio.gather(read(x.proc.stdout, 1), read(x.proc.stderr, 2))
        timed_out = False
        try:
            timeout = x.spec.timeout_ms / 1000 if x.spec.timeout_ms else None
            await asyncio.wait_for(x.proc.wait(), timeout)
        except asyncio.TimeoutError:  # noqa: UP041 - Python 3.10 has a distinct exception.
            timed_out = True
            x.proc.kill()
            await x.proc.wait()
        await readers
        async with x.changed:
            rc = x.proc.returncode or 0
            if timed_out:
                x.state = epb.EXECUTION_STATE_TIMED_OUT
            elif rc < 0:
                x.state, x.signal = epb.EXECUTION_STATE_SIGNALED, -rc
            else:
                x.state, x.exit_code = epb.EXECUTION_STATE_EXITED, rc
            x.ended_ms = int(time.time() * 1000)
            x.changed.notify_all()

    async def _follow(self, x: _Execution, from_offset: int, cap: int | None, resp_cls: Any):
        sent = {1: from_offset, 2: from_offset}
        total = 0
        truncated = False
        yield resp_cls(
            event=epb.ExecEvent(
                started=epb.RunStarted(execution_id=x.id, started_at_unix_ms=x.started_ms)
            )
        )
        while True:
            async with x.changed:
                done = x.state != epb.EXECUTION_STATE_RUNNING
                pending = [
                    (w, bytes(x.out[w][sent[w] :]), sent[w])
                    for w in (1, 2)
                    if len(x.out[w]) > sent[w]
                ]
                if not pending and not done:
                    await x.changed.wait()
                    continue
            for which, data, off in pending:
                sent[which] = off + len(data)
                if cap is not None and total + len(data) > cap:
                    truncated = True
                    continue
                total += len(data)
                if self._b.drop_stream_after is not None and total > self._b.drop_stream_after:
                    self._b.drop_stream_after = None
                    raise ConnectError(Code.UNAVAILABLE, "injected stream drop")
                yield resp_cls(
                    event=epb.ExecEvent(output=epb.OutputChunk(stream=which, data=data, offset=off))
                )
            if done and all(len(x.out[w]) <= sent[w] for w in (1, 2)):
                yield resp_cls(event=x.exited(truncated))
                return

    async def run(self, req: epb.RunRequest, *, headers=None, timeout_ms=None):
        self._auth("run", headers)
        if req.spec.stdin:
            raise ConnectError(
                Code.INVALID_ARGUMENT, "Run does not accept inline stdin; use SendInput"
            )
        x = await self._spawn(req.spec, keep_stdin=False)
        async for msg in self._follow(x, 0, self._b.run_cap, epb.RunResponse):
            yield msg

    async def attach(self, req: epb.AttachRequest, *, headers=None, timeout_ms=None):
        self._auth("attach", headers)
        x = self._exec(req.execution_id)
        async for msg in self._follow(x, req.from_offset, None, epb.AttachResponse):
            yield msg

    def _exec(self, exec_id: str) -> _Execution:
        if exec_id not in self._b.executions:
            raise ConnectError(Code.NOT_FOUND, f"execution {exec_id} not found")
        return self._b.executions[exec_id]

    async def start(self, req, *, headers=None, timeout_ms=None):
        self._auth("start", headers)
        if req.spec.stdin:
            raise ConnectError(
                Code.INVALID_ARGUMENT, "Start does not accept inline stdin; use SendInput"
            )
        x = await self._spawn(req.spec, keep_stdin=True)
        return epb.StartResponse(execution=x.proto())

    async def get(self, req, *, headers=None, timeout_ms=None):
        self._auth("get", headers)
        return epb.GetResponse(execution=self._exec(req.execution_id).proto())

    async def list(self, req, *, headers=None, timeout_ms=None):
        self._auth("list", headers)
        xs = [x.proto() for x in self._b.executions.values()]
        return epb.ListResponse(executions=xs)

    async def wait(self, req, *, headers=None, timeout_ms=None):
        self._auth("wait", headers)
        x = self._exec(req.execution_id)
        try:
            async with x.changed:
                await asyncio.wait_for(
                    x.changed.wait_for(lambda: x.state != epb.EXECUTION_STATE_RUNNING),
                    req.deadline_ms / 1000 if req.deadline_ms else None,
                )
        except asyncio.TimeoutError:  # noqa: UP041 - Python 3.10 has a distinct exception.
            pass
        return epb.WaitResponse(execution=x.proto())

    async def send_input(self, req, *, headers=None, timeout_ms=None):
        self._auth("send_input", headers)
        x = self._exec(req.execution_id)
        assert x.proc is not None and x.proc.stdin is not None
        if x.state != epb.EXECUTION_STATE_RUNNING:
            # sandboxd answers this when the command ends during the call.
            if self._b.ends_during_send:
                raise ConnectError(Code.UNAVAILABLE, "execution is not reading stdin")
            raise ConnectError(Code.FAILED_PRECONDITION, "execution is not running")
        # Like sandboxd: take what fits into the pipe, and close only after all of it.
        taken = 0
        if req.data:
            pipe = x.proc.stdin.get_extra_info("pipe")
            # asyncio closes the pipe just before the command counts as ended.
            if pipe.closed:
                raise ConnectError(Code.FAILED_PRECONDITION, "execution stdin is closed")
            try:
                taken = os.write(pipe.fileno(), req.data)
            except BlockingIOError:
                raise ConnectError(
                    Code.RESOURCE_EXHAUSTED, "execution stdin pipe is full"
                ) from None
            except BrokenPipeError:
                raise ConnectError(Code.FAILED_PRECONDITION, "execution stdin is closed") from None
        x.stdin_bytes += taken
        if taken < len(req.data) and self._b.aborts_short_writes:
            raise ConnectError(Code.ABORTED, "only a part of the input was written")
        if req.close_stdin and taken == len(req.data):
            x.proc.stdin.close()
        return epb.SendInputResponse(stdin_bytes=x.stdin_bytes)

    async def signal(self, req, *, headers=None, timeout_ms=None):
        self._auth("signal", headers)
        x = self._exec(req.execution_id)
        if x.proc and x.proc.returncode is None:
            x.proc.kill() if req.signal == epb.SIGNAL_KILL else x.proc.terminate()
            await x.proc.wait()
        return epb.SignalResponse(execution=x.proto())


class FakeData:
    """``data.v1`` over the sandbox's workspace directory (jailed)."""

    def __init__(self, backend: FakeBackend, sandbox_id: str) -> None:
        self._b = backend
        self._root = backend.workspace(sandbox_id)
        self._exec = FakeExec(backend, sandbox_id)

    def __getattr__(self, method: str):
        # Methods without a behaviour here are recorded and answered from
        # ``backend.cloud_replies`` (a response message).
        async def call(req, *, headers=None, timeout_ms=None):
            self._b.faults.check(f"data.{method}")
            self._b.cloud_calls.append((method, req))
            return self._b.cloud_replies[method]

        return call

    def _path(self, rel: str) -> Path:
        p = (self._root / rel.lstrip("/")).resolve()
        if not p.is_relative_to(self._root.resolve()):
            raise ConnectError(Code.PERMISSION_DENIED, "path escapes the workspace")
        return p

    def _meta(self, p: Path) -> dpb.FileMetadata:
        st = p.lstat()
        kind = dpb.FILE_TYPE_DIRECTORY if p.is_dir() else dpb.FILE_TYPE_FILE
        return dpb.FileMetadata(
            path=str(p.relative_to(self._root.resolve())),
            name=p.name,
            type=kind,
            size_bytes=st.st_size,
            mode=st.st_mode & 0o777,
            modified_at_unix_ms=int(st.st_mtime * 1000),
        )

    def _existing(self, rel: str) -> Path:
        p = self._path(rel)
        if not p.exists():
            raise ConnectError(Code.NOT_FOUND, f"{rel} not found")
        return p

    async def read_file_stream(self, req, *, headers=None, timeout_ms=None):
        self._exec._auth("read_file_stream", headers)
        data = self._existing(req.path).read_bytes()
        for off in range(0, len(data), 65536):
            yield dpb.ReadFileStreamResponse(data=data[off : off + 65536], offset=off)
        yield dpb.ReadFileStreamResponse(eof=True, offset=len(data))

    async def write_file_stream(self, requests, *, headers=None, timeout_ms=None):
        self._exec._auth("write_file_stream", headers)
        p: Path | None = None
        buf = bytearray()
        append = False
        async for chunk in requests:
            p, append = self._path(chunk.path), chunk.append
            buf += chunk.data
        assert p is not None
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("ab" if append else "wb") as file:
            file.write(buf[: self._b.write_cap])
        meta = self._meta(p)
        if self._b.hides_writes:
            p.unlink()
        return dpb.WriteFileStreamResponse(metadata=meta)

    async def list_directory(self, req, *, headers=None, timeout_ms=None):
        self._exec._auth("list_directory", headers)
        p = self._existing(req.path or ".")
        it = p.rglob("*") if req.recursive else p.iterdir()
        return dpb.ListDirectoryResponse(entries=[self._meta(c) for c in sorted(it)])

    async def stat_path(self, req, *, headers=None, timeout_ms=None):
        self._exec._auth("stat_path", headers)
        return dpb.StatPathResponse(metadata=self._meta(self._existing(req.path)))

    async def make_directory(self, req, *, headers=None, timeout_ms=None):
        self._exec._auth("make_directory", headers)
        p = self._path(req.path)
        p.mkdir(parents=True, exist_ok=True)
        return dpb.MakeDirectoryResponse(metadata=self._meta(p))

    async def remove_path(self, req, *, headers=None, timeout_ms=None):
        self._exec._auth("remove_path", headers)
        p = self._path(req.path)
        if not p.exists():
            return dpb.RemovePathResponse(removed=False)
        shutil.rmtree(p) if p.is_dir() else p.unlink()
        return dpb.RemovePathResponse(removed=True)


class FakeEvents:
    """``events.v1``: streams the events scripted in ``backend.cloud_replies["watch_events"]``."""

    def __init__(self, backend: FakeBackend, sandbox_id: str) -> None:
        self._b = backend
        self._sid = sandbox_id

    async def watch_events(self, req, *, headers=None, timeout_ms=None):
        self._b.faults.check("events.watch_events")
        if dict(headers or {}).get("authorization") != f"Bearer {self._b.tokens.get(self._sid)}":
            raise ConnectError(Code.UNAUTHENTICATED, "data-plane token rejected")
        self._b.cloud_calls.append(("watch_events", req))
        for event in self._b.cloud_replies.get("watch_events", []):
            yield evpb.WatchEventsResponse(event=event)


class FakeDesktop:
    """``desktop.v1``: records each request and returns the response message scripted in
    ``backend.cloud_replies[method]`` (an empty response when unscripted)."""

    def __init__(self, backend: FakeBackend, sandbox_id: str) -> None:
        self._b = backend
        self._sid = sandbox_id

    def __getattr__(self, method: str):
        async def call(req, *, headers=None, timeout_ms=None):
            self._b.faults.check(f"desktop.{method}")
            sent = dict(headers or {})
            if sent.get("authorization") != f"Bearer {self._b.desktop_tokens.get(self._sid)}":
                raise ConnectError(Code.UNAUTHENTICATED, "desktop token rejected")
            owner = self._b.display_owners.get(getattr(req, "display", ""))
            if owner is not None and sent.get("x-zeish-window-owner") != owner:
                raise ConnectError(Code.PERMISSION_DENIED, "display is owned by another session")
            self._b.cloud_calls.append((method, req))
            reply = self._b.cloud_replies.get(method)
            if reply is None:
                name = "".join(w.title() for w in method.split("_"))
                return getattr(dkpb, f"{name}Response")()
            return reply

        return call


class _Plane:
    def __init__(self, backend: FakeBackend, sandbox_id: str) -> None:
        self.exec = FakeExec(backend, sandbox_id)
        self.data = FakeData(backend, sandbox_id)
        self.events = FakeEvents(backend, sandbox_id)
        self.desktop = FakeDesktop(backend, sandbox_id)


class FakeBackend:
    def __init__(
        self, api_key: str = "test-key", *, ready_after: int = 1, token_ttl: float = 600
    ) -> None:
        self.api_key = api_key
        self.ready_after = ready_after
        # A server that holds an access request until the sandbox runs.
        self.waits_for_start = False
        self.token_ttl = token_ttl
        self.faults = Faults()
        self.sandboxes: dict[str, cpb.Sandbox] = {}
        self.snapshots: dict[str, list[cpb.Snapshot]] = defaultdict(list)
        self.policy_rules: dict[str, str] = {}
        self.replies: dict[str, cpb.CreateSandboxResponse] = {}
        self.tokens: dict[str, str] = {}
        self.desktop_tokens: dict[str, str] = {}
        self.display_owners: dict[str, str] = {}  # display -> required x-zeish-window-owner
        self.executions: dict[str, _Execution] = {}
        self._polls: dict[str, int] = defaultdict(int)
        self.run_cap: int | None = 8 << 20
        self.ends_during_send = False
        self.aborts_short_writes = False
        self.hides_writes = False  # as when a volume is mounted over the file
        self.write_cap: int | None = None  # bytes kept of each file write
        self.drop_stream_after: int | None = None
        self._tmp = Path(tempfile.mkdtemp(prefix="zeish-fake-"))
        self.root = self._tmp / "root"
        self.root.mkdir()
        self.control = FakeControl(self)
        self.templates = FakeTemplates(self)
        self.policies = FakePolicies(self)
        self.cloud_calls: list[tuple[str, Message]] = []
        self.cloud_replies: dict[str, Any] = {}
        self.secrets = FakeService(self, spb.SecretsResponse)
        self.ssh_keys = FakeService(self, kpb.SshKeysResponse)
        self.access = FakeService(self, apb.ProgrammaticAccessResponse)
        self.resources = FakeService(self, rpb.CreateNetworkResponse)
        self.files = FakeService(self, fpb.FilesResponse)
        self.organizations = FakeService(self, opb.OrganizationsResponse)
        self.usage = FakeService(self, upb.UsageResponse)
        self.billing = FakeService(self, bpb.BillingResponse)
        self.limits = FakeService(self, lpb.UpdateOrganizationLimitsResponse)
        self.audit = FakeService(self, aupb.AuditResponse)
        self.users = FakeService(self, uspb.UsersResponse)
        self.support = FakeService(self, suppb.SupportResponse)
        self.auth = FakeService(self, apb2.AuthResponse)

    def new_sandbox(self, name: str, template_id: str, labels: dict[str, str]) -> cpb.Sandbox:
        sb = cpb.Sandbox(
            id=f"sbx-{uuid.uuid4().hex[:8]}",
            name=name,
            template_id=template_id,
            guest_os="windows" if template_id == "windows" else "linux",
            labels=labels,
            status=cpb.SANDBOX_STATE_CREATING,
            created_at=_now(),
        )
        self.sandboxes[sb.id] = sb
        self.workspace(sb.id).mkdir(parents=True, exist_ok=True)
        return sb

    def advance(self, sb: cpb.Sandbox) -> None:
        self._polls[sb.id] += 1
        if sb.status == cpb.SANDBOX_STATE_CREATING and self._polls[sb.id] >= self.ready_after:
            sb.status = RUNNING

    def workspace(self, sandbox_id: str) -> Path:
        return self._tmp / "ws" / sandbox_id

    def data_plane(self, url: str) -> _Plane:
        return _Plane(self, url.removeprefix("fake://"))

    def expire_tokens(self) -> None:
        """Rotate every data-plane token server-side (cached client tokens now fail)."""
        for k in self.tokens:
            self.tokens[k] = f"rotated-{uuid.uuid4().hex[:6]}"

    async def aclose(self) -> None:
        for x in self.executions.values():
            if x.proc and x.proc.returncode is None:
                x.proc.kill()
        shutil.rmtree(self._tmp, ignore_errors=True)
