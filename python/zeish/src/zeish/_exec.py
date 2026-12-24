"""Process execution over ``zeish.sandbox.exec.v1`` (sandboxd).

``run`` collects, ``stream`` yields events, ``start`` detaches and returns a handle.
A ``Run`` stream that drops after the process started is resumed through ``Attach``
from the last byte seen on each stream, so callers see every byte exactly once.
"""

from __future__ import annotations

import asyncio
import shlex
import time
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Mapping, Sequence
from contextlib import aclosing
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from zeish._errors import InvalidRequestError, RateLimitedError, UnavailableError, ZeishError
from zeish.sandbox.exec.v1 import exec_pb2 as pb

if TYPE_CHECKING:
    from zeish._sandbox import _DataAccess

ExecState = Literal["running", "exited", "signaled", "timed_out", "failed_to_start", "unknown"]
StreamName = Literal["stdout", "stderr"]
Command = str | Sequence[str]

_STATES: dict[int, ExecState] = {
    pb.EXECUTION_STATE_RUNNING: "running",
    pb.EXECUTION_STATE_EXITED: "exited",
    pb.EXECUTION_STATE_SIGNALED: "signaled",
    pb.EXECUTION_STATE_TIMED_OUT: "timed_out",
    pb.EXECUTION_STATE_FAILED_TO_START: "failed_to_start",
}
_STREAMS: dict[int, StreamName] = {
    pb.OUTPUT_STREAM_STDOUT: "stdout",
    pb.OUTPUT_STREAM_STDERR: "stderr",
}
_SIGNALS = {
    "term": pb.SIGNAL_TERM,
    "kill": pb.SIGNAL_KILL,
    "int": pb.SIGNAL_INT,
    "hup": pb.SIGNAL_HUP,
    "quit": pb.SIGNAL_QUIT,
}


@dataclass(frozen=True)
class Started:
    execution_id: str


@dataclass(frozen=True)
class Output:
    stream: StreamName
    data: bytes
    offset: int


@dataclass(frozen=True)
class Exited:
    state: ExecState
    exit_code: int
    signal: int = 0
    truncated: bool = False


ExecEvent = Started | Output | Exited


@dataclass
class ExecResult:
    exit_code: int
    state: ExecState
    stdout_bytes: bytes = b""
    stderr_bytes: bytes = b""
    signal: int = 0
    execution_id: str = ""
    duration: float = 0.0
    # sandboxd stopped framing output (Run caps at 8 MiB); use start()+attach() for more.
    truncated: bool = False

    @property
    def stdout(self) -> str:
        return self.stdout_bytes.decode("utf-8", errors="replace")

    @property
    def stderr(self) -> str:
        return self.stderr_bytes.decode("utf-8", errors="replace")

    @property
    def ok(self) -> bool:
        return self.state == "exited" and self.exit_code == 0

    def check(self) -> ExecResult:
        """Raise ``ExecError`` unless the command exited 0."""
        if not self.ok:
            raise ExecError(self)
        return self


class ExecError(ZeishError):
    def __init__(self, result: ExecResult) -> None:
        tail = (result.stderr or result.stdout)[-2000:]
        super().__init__(
            f"command {result.state} (exit {result.exit_code}): {tail}", code="failed_precondition"
        )
        self.result = result


@dataclass
class ExecDefaults:
    """Applied to every exec unless overridden per call: ``docker exec`` semantics.

    HOOK(P1-3): populated from ``Template.image`` (WorkingDir, Env, User) once templates
    built from OCI images expose their image config.
    """

    cwd: str | None = None
    env: dict[str, str] = field(default_factory=dict)
    user: str | int | None = None


def command_spec(
    cmd: Command,
    *,
    cwd: str | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
    stdin: bytes | None = None,
    user: str | int | None = None,
    label: str = "",
) -> pb.CommandSpec:
    """Build a CommandSpec. ``str`` runs via ``/bin/sh -c``; a sequence is exec'd directly.

    A non-root ``user`` wraps the command with ``su`` (names) or ``setpriv`` (numeric IDs),
    since sandboxd runs commands as root.
    """
    if user is not None and str(user) not in ("root", "0"):
        line = cmd if isinstance(cmd, str) else shlex.join(cmd)
        if isinstance(user, int) or str(user).isdigit():
            uid = shlex.quote(str(user))
            cmd = (
                f"setpriv --reuid={uid} --regid={uid} --clear-groups /bin/sh -c {shlex.quote(line)}"
            )
        else:
            cmd = f"su -s /bin/sh {shlex.quote(str(user))} -c {shlex.quote(line)}"
    spec = pb.CommandSpec(
        working_dir=cwd or "",
        env=dict(env or {}),
        timeout_ms=int(timeout * 1000) if timeout else 0,
        stdin=stdin or b"",
        label=label,
    )
    if isinstance(cmd, str):
        spec.shell = cmd
    else:
        spec.argv.extend(cmd)
    return spec


def to_event(ev: pb.ExecEvent) -> ExecEvent:
    kind = ev.WhichOneof("event")
    if kind == "started":
        return Started(ev.started.execution_id)
    if kind == "output":
        return Output(_STREAMS.get(ev.output.stream, "stdout"), ev.output.data, ev.output.offset)
    if kind == "exited":
        x = ev.exited
        return Exited(
            _STATES.get(x.state, "unknown"), x.exit_code, x.term_signal, x.output_truncated
        )
    raise UnavailableError(f"unexpected exec event {kind!r}")


def result_from_execution(x: pb.Execution) -> ExecResult:
    return ExecResult(
        exit_code=x.exit_code,
        state=_STATES.get(x.state, "unknown"),
        stdout_bytes=x.stdout_tail,
        stderr_bytes=x.stderr_tail,
        signal=x.term_signal,
        execution_id=x.execution_id,
        duration=max(0.0, (x.ended_at_unix_ms - x.started_at_unix_ms) / 1000)
        if x.ended_at_unix_ms
        else 0.0,
        truncated=x.stdout_truncated or x.stderr_truncated,
    )


class AsyncTerminal:
    """An interactive PTY (``sandbox.exec.terminal``).

    Iterate for the raw output; ``write`` sends keystrokes. After the output ends
    ``exit_code`` is the process's exit status (``None`` if the stream closed without one).

    >>> async with sandbox.exec.terminal("bash", cols=100, rows=30) as term:
    ...     await term.write("echo hi\\nexit\\n")
    ...     async for chunk in term:
    ...         print(chunk.decode(), end="")
    """

    def __init__(self, access: _DataAccess, spec: pb.CommandSpec, size: tuple[int, int]) -> None:
        self._access = access
        self._queue: asyncio.Queue[pb.OpenTerminalRequest | None] = asyncio.Queue()
        self._queue.put_nowait(pb.OpenTerminalRequest(open=spec))
        if size != (0, 0):
            self._queue.put_nowait(
                pb.OpenTerminalRequest(resize=pb.TerminalSize(cols=size[0], rows=size[1]))
            )
        # The stream is read by a task of its own, so ``close`` can cancel a receive that is
        # waiting on an idle shell; closing a generator that is mid-receive would raise.
        self._pump: asyncio.Task[None] | None = None
        # Bounded, so a fast command applies backpressure to the stream instead of growing
        # memory while nobody reads.
        self._responses: asyncio.Queue[pb.OpenTerminalResponse | BaseException | None] = (
            asyncio.Queue(maxsize=64)
        )
        self.exit_code: int | None = None

    async def _requests(self) -> AsyncIterator[pb.OpenTerminalRequest]:
        while (item := await self._queue.get()) is not None:
            yield item

    async def _read(self) -> None:
        try:
            async with aclosing(
                self._access.bidi_stream("exec", "open_terminal", self._requests())
            ) as stream:
                async for resp in stream:
                    await self._responses.put(resp)
        except asyncio.CancelledError:
            # ``close`` signals the end of output itself.
            raise
        except Exception as error:
            await self._responses.put(error)
        await self._responses.put(None)

    async def __aenter__(self) -> AsyncTerminal:
        self._pump = asyncio.create_task(self._read())
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def write(self, data: bytes | str) -> None:
        """Send keystrokes."""
        payload = data.encode() if isinstance(data, str) else data
        await self._queue.put(pb.OpenTerminalRequest(stdin=payload))

    async def resize(self, cols: int, rows: int) -> None:
        await self._queue.put(pb.OpenTerminalRequest(resize=pb.TerminalSize(cols=cols, rows=rows)))

    async def close(self) -> None:
        """End the input side and release the stream."""
        await self._queue.put(None)
        if self._pump is not None:
            self._pump.cancel()
            await asyncio.gather(self._pump, return_exceptions=True)
            # The pump is gone, possibly before it ever ran: drop what is buffered and wake
            # any reader with the end-of-output marker.
            while not self._responses.empty():
                self._responses.get_nowait()
            self._responses.put_nowait(None)

    def __aiter__(self) -> AsyncIterator[bytes]:
        return self._output()

    async def _output(self) -> AsyncIterator[bytes]:
        if self._pump is None:
            raise ZeishError("use the terminal inside `async with`")
        while (resp := await self._responses.get()) is not None:
            if isinstance(resp, BaseException):
                raise resp
            kind = resp.WhichOneof("payload")
            if kind == "data":
                yield resp.data
            elif kind == "exited":
                self.exit_code = resp.exited.exit_code
                return


class AsyncExec:
    """``sandbox.exec``."""

    def __init__(self, access: _DataAccess, defaults: ExecDefaults) -> None:
        self._access = access
        self.defaults = defaults

    def terminal(
        self,
        cmd: Command | None = None,
        *,
        cols: int = 0,
        rows: int = 0,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        user: str | int | None = None,
    ) -> AsyncTerminal:
        """Open an interactive PTY running ``cmd`` (default: a shell). Use it with
        ``async with``. A zero ``cols``/``rows`` leaves the size to the server."""
        if cmd is None:
            # Without a command, the sandbox starts the shell of its own system.
            cmd = "/bin/sh" if self._access.is_linux else ()
        return AsyncTerminal(
            self._access, self._spec(cmd, cwd, env, None, None, user), (cols, rows)
        )

    def _spec(
        self,
        cmd: Command,
        cwd: str | None,
        env: Mapping[str, str] | None,
        timeout: float | None,
        stdin: bytes | None,
        user: str | int | None,
        label: str = "",
    ) -> pb.CommandSpec:
        d = self.defaults
        user = user if user is not None else d.user
        if user is not None:
            self._access.require_linux("running a command as another user is")
        return command_spec(
            cmd,
            cwd=cwd if cwd is not None else d.cwd,
            env={**d.env, **(env or {})},
            timeout=timeout,
            stdin=stdin,
            user=user,
            label=label,
        )

    async def run(
        self,
        cmd: Command,
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109 - timeout is part of the public command API.
        stdin: bytes | None = None,
        user: str | int | None = None,
        on_output: Callable[[Output], None] | None = None,
    ) -> ExecResult:
        """Run to completion and collect output. Never raises on a non-zero exit."""
        t0 = time.monotonic()
        buf: dict[StreamName, bytearray] = {"stdout": bytearray(), "stderr": bytearray()}
        exec_id = ""
        async with aclosing(
            self.stream(cmd, cwd=cwd, env=env, timeout=timeout, stdin=stdin, user=user)
        ) as events:
            async for ev in events:
                if isinstance(ev, Started):
                    exec_id = ev.execution_id
                elif isinstance(ev, Output):
                    buf[ev.stream] += ev.data
                    if on_output:
                        on_output(ev)
                else:
                    return ExecResult(
                        exit_code=ev.exit_code,
                        state=ev.state,
                        stdout_bytes=bytes(buf["stdout"]),
                        stderr_bytes=bytes(buf["stderr"]),
                        signal=ev.signal,
                        execution_id=exec_id,
                        duration=time.monotonic() - t0,
                        truncated=ev.truncated,
                    )
        raise UnavailableError("exec stream ended without an exit event")

    async def stream(  # noqa: ASYNC109 - timeout is part of the public command API.
        self,
        cmd: Command,
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109 - timeout is part of the public command API.
        stdin: bytes | None = None,
        user: str | int | None = None,
    ) -> AsyncGenerator[ExecEvent, None]:
        """Yield ``Started``, then ``Output`` chunks, then one ``Exited``."""
        if stdin is not None:
            execution = await self.start(
                cmd, cwd=cwd, env=env, timeout=timeout, stdin=stdin, user=user
            )
            yield Started(execution.id)
            async with aclosing(execution.attach()) as events:
                async for ev in events:
                    yield ev
            return
        spec = self._spec(cmd, cwd, env, timeout, None, user)
        try:
            async with aclosing(
                self._access.server_stream("exec", "run", pb.RunRequest(spec=spec))
            ) as resps:
                async for resp in resps:
                    ev = to_event(resp.event)
                    yield ev
                    if isinstance(ev, Exited):
                        return
        except UnavailableError as err:
            raise UnavailableError(
                "Run stream dropped; Run executions cannot be resumed. Use exec.start() "
                "for attachable commands."
            ) from err
        raise UnavailableError(
            "Run stream ended without an exit event; Run executions cannot be resumed. "
            "Use exec.start() for attachable commands."
        )

    async def start(  # noqa: ASYNC109 - timeout is part of the public command API.
        self,
        cmd: Command,
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109 - timeout is part of the public command API.
        stdin: bytes | None = None,
        user: str | int | None = None,
        label: str = "",
    ) -> AsyncExecution:
        """Start detached. The process keeps running (and its output retained) without us."""
        spec = self._spec(cmd, cwd, env, timeout, None, user, label)
        resp = await self._access.unary(
            "exec", "start", pb.StartRequest(spec=spec), idempotent=False
        )
        execution = AsyncExecution(self._access, resp.execution.execution_id)
        if stdin is not None:
            try:
                await execution.send_input(stdin, close=True)
            except (InvalidRequestError, UnavailableError) as err:
                # Like ``subprocess``: a command may end, or close its stdin, without
                # reading everything. While it ends, the sandbox may say "unavailable".
                closed = err.code == "failed_precondition"
                if not closed and (await execution.status()).state == "running":
                    raise
        return execution

    async def list(self, *, running_only: bool = False, label: str = "") -> list[ExecResult]:
        resp = await self._access.unary(
            "exec", "list", pb.ListRequest(running_only=running_only, label=label), idempotent=True
        )
        return [result_from_execution(x) for x in resp.executions]


# A command's stdin is a pipe that usually holds 64 KiB, and the sandbox takes only what fits.
_STDIN_MIN = 64 << 10
_STDIN_MAX = 1 << 20
# How long a command may leave its stdin full before sending fails.
_STDIN_STALL = 300.0


class AsyncExecution:
    """Handle to a detached execution."""

    def __init__(self, access: _DataAccess, execution_id: str) -> None:
        self._access = access
        self.id = execution_id
        self._stdin_lock = asyncio.Lock()

    async def status(self) -> ExecResult:
        resp = await self._access.unary(
            "exec", "get", pb.GetRequest(execution_id=self.id), idempotent=True
        )
        return result_from_execution(resp.execution)

    async def wait(self, timeout: float | None = None) -> ExecResult:  # noqa: ASYNC109
        """Wait for exit; returns the still-running state if ``timeout`` elapses.

        Output in the result is the retained tail; use ``attach()`` for all of it.
        """
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            # Bounded server-side waits keep idle proxies from cutting the request.
            step = 30.0 if deadline is None else max(0.0, min(30.0, deadline - time.monotonic()))
            resp = await self._access.unary(
                "exec",
                "wait",
                pb.WaitRequest(execution_id=self.id, deadline_ms=max(1, int(step * 1000))),
                idempotent=True,
                rpc_timeout=step + 30,
            )
            result = result_from_execution(resp.execution)
            if result.state != "running" or (deadline and time.monotonic() >= deadline):
                return result

    def attach(self, from_offset: int = 0) -> AsyncGenerator[ExecEvent, None]:
        """Stream output from ``from_offset`` (per stream) through exit."""
        return _attach(self._access, self.id, {"stdout": from_offset, "stderr": from_offset})

    async def send_input(self, data: bytes, *, close: bool = False) -> int:
        """Send all of ``data`` to the command, and wait while it is not reading.

        Returns the bytes its stdin has taken so far. Raises if the command takes nothing
        for five minutes, or ends before it has everything.
        """
        async with self._stdin_lock:
            if not data:
                return await self._send_input(b"", close)
            total = start = await self._send_input(b"", False)
            size, pause = _STDIN_MIN, 0.01
            progress = time.monotonic()
            while (sent := total - start) < len(data):
                piece = data[sent : sent + size]
                try:
                    now = await self._send_input(piece, close and sent + len(piece) == len(data))
                except RateLimitedError:  # The pipe is full.
                    now = total
                except ZeishError as err:
                    if err.code != "aborted":
                        raise
                    # Only a part was written before the sandbox stopped waiting.
                    now = await self._send_input(b"", False)
                if not total <= now <= total + len(piece):
                    raise ZeishError(
                        f"stdin took {now - total} bytes of {len(piece)}; "
                        "is something else writing to this command?"
                    )
                if now > total:
                    # Sending again what did not fit is wasted, so follow what is taken.
                    size = min(size * 2, _STDIN_MAX) if now - total == size else _STDIN_MIN
                    total, pause, progress = now, 0.01, time.monotonic()
                    continue
                if time.monotonic() - progress > _STDIN_STALL:
                    raise UnavailableError(
                        f"the command stopped reading its stdin after {sent} of {len(data)} bytes"
                    )
                await asyncio.sleep(pause)
                pause = min(pause * 2, 0.5)
            return total

    async def _send_input(self, data: bytes, close: bool) -> int:
        resp = await self._access.unary(
            "exec",
            "send_input",
            pb.SendInputRequest(execution_id=self.id, data=data, close_stdin=close),
            idempotent=False,
        )
        return resp.stdin_bytes

    async def close_stdin(self) -> None:
        await self.send_input(b"", close=True)

    async def signal(self, signal: str = "term") -> ExecResult:
        resp = await self._access.unary(
            "exec",
            "signal",
            pb.SignalRequest(execution_id=self.id, signal=_SIGNALS[signal]),
            idempotent=True,
        )
        return result_from_execution(resp.execution)

    async def kill(self) -> ExecResult:
        return await self.signal("kill")


async def _attach(
    access: _DataAccess, execution_id: str, seen: dict[StreamName, int]
) -> AsyncGenerator[ExecEvent, None]:
    """Attach and yield only bytes past ``seen`` on each stream (Attach takes one offset)."""
    req = pb.AttachRequest(execution_id=execution_id, from_offset=min(seen.values()))
    async with aclosing(access.server_stream("exec", "attach", req)) as resps:
        async for resp in resps:
            ev = to_event(resp.event)
            if isinstance(ev, Started):
                continue
            if isinstance(ev, Output):
                have = seen[ev.stream]
                end = ev.offset + len(ev.data)
                if ev.offset > have:
                    raise UnavailableError(
                        "Attach output starts beyond the requested offset; the missing prefix "
                        "has expired from the server's output journal"
                    )
                if end <= have:
                    continue
                if ev.offset < have:
                    ev = Output(ev.stream, ev.data[have - ev.offset :], have)
                seen[ev.stream] = end
            yield ev
            if isinstance(ev, Exited):
                return
    raise UnavailableError(f"attach to {execution_id} ended without an exit event")
