"""Files: the workspace API (``data.v1``, jailed to /workspace) and absolute-path transfer.

``upload``/``download`` move a file or a directory to or from any absolute path, as root,
by streaming a tar archive through the exec plane. The guest needs ``tar`` and ``sh``
(every Linux image Harbor/TB2 uses has both). Nothing is held in memory beyond one
1 MiB chunk; archives spool to disk past 8 MiB.
"""

from __future__ import annotations

import os
import posixpath
import shutil
import tarfile
import tempfile
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO, TYPE_CHECKING

from zeish._errors import NotFoundError, ZeishError
from zeish._exec import ExecResult, Exited, Output, Started, _attach, command_spec, to_event
from zeish.sandbox.data.v1 import data_pb2 as dpb
from zeish.sandbox.exec.v1 import exec_pb2 as epb

if TYPE_CHECKING:
    from zeish._sandbox import _DataAccess

CHUNK = 1 << 20
_SPOOL = 8 << 20
_MISSING = 44  # exit code the download script uses for a missing path

# $1 = target directory. Extracting as root keeps archive modes; owners are root (see _pack).
_UNPACK = 'mkdir -p "$1" && exec tar -xf - -C "$1"'
_PACK = (
    'if [ -d "$1" ]; then cd "$1" && exec tar -cf - .; '
    'elif [ -e "$1" ]; then cd "$(dirname "$1")" && exec tar -cf - "$(basename "$1")"; '
    f'else echo "no such file or directory: $1" >&2; exit {_MISSING}; fi'
)


@dataclass(frozen=True)
class FileInfo:
    path: str
    name: str
    type: str  # "file" | "directory" | "symlink" | "unknown"
    size: int
    mode: int
    modified_at_ms: int


_TYPES = {dpb.FILE_TYPE_FILE: "file", dpb.FILE_TYPE_DIRECTORY: "directory", dpb.FILE_TYPE_SYMLINK: "symlink"}


def _info(m: dpb.FileMetadata) -> FileInfo:
    return FileInfo(m.path, m.name, _TYPES.get(m.type, "unknown"), m.size_bytes, m.mode, m.modified_at_unix_ms)


class AsyncFiles:
    """``sandbox.files``."""

    def __init__(self, access: _DataAccess) -> None:
        self._access = access

    # -- workspace API (paths relative to, and jailed in, /workspace) ----------------

    async def read(self, path: str) -> bytes:
        out = bytearray()
        async for chunk in self.read_stream(path):
            out += chunk
        return bytes(out)

    async def read_stream(self, path: str) -> AsyncIterator[bytes]:
        req = dpb.ReadFileStreamRequest(path=path)
        async for resp in self._access.server_stream("data", "read_file_stream", req):
            if resp.data:
                yield resp.data
            if resp.eof:
                return

    async def write(self, path: str, data: bytes, *, mode: int = 0) -> FileInfo:
        async def chunks() -> AsyncIterator[dpb.WriteFileStreamRequest]:
            for off in range(0, max(len(data), 1), CHUNK):
                piece = data[off : off + CHUNK]
                yield dpb.WriteFileStreamRequest(
                    path=path,
                    data=piece,
                    offset=off,
                    eof=off + CHUNK >= len(data),
                    create_parents=True,
                    mode=mode,
                )

        resp = await self._access.client_stream("data", "write_file_stream", chunks)
        return _info(resp.metadata)

    async def list(self, path: str = ".", *, recursive: bool = False) -> list[FileInfo]:
        resp = await self._access.unary(
            "data", "list_directory", dpb.ListDirectoryRequest(path=path, recursive=recursive), idempotent=True
        )
        return [_info(m) for m in resp.entries]

    async def stat(self, path: str) -> FileInfo:
        resp = await self._access.unary("data", "stat_path", dpb.StatPathRequest(path=path), idempotent=True)
        return _info(resp.metadata)

    async def exists(self, path: str) -> bool:
        try:
            await self.stat(path)
            return True
        except NotFoundError:
            return False

    async def mkdir(self, path: str) -> FileInfo:
        resp = await self._access.unary(
            "data", "make_directory", dpb.MakeDirectoryRequest(path=path, parents=True), idempotent=True
        )
        return _info(resp.metadata)

    async def remove(self, path: str, *, recursive: bool = False) -> bool:
        resp = await self._access.unary(
            "data", "remove_path", dpb.RemovePathRequest(path=path, recursive=recursive), idempotent=True
        )
        return resp.removed

    # -- transfer (any absolute path, as root) ----------------------------------------

    async def upload(self, local: str | os.PathLike[str], remote: str) -> None:
        """Copy a local file to ``remote`` (a file path) or a local dir's contents into ``remote``."""
        src = Path(local)
        if not src.exists():
            raise FileNotFoundError(src)
        with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
            if src.is_dir():
                _pack(archive, src, arcname=".")
                target = remote
            else:
                _pack(archive, src, arcname=posixpath.basename(remote.rstrip("/")))
                target = posixpath.dirname(remote.rstrip("/")) or "/"
            size = archive.tell()
            archive.seek(0)
            await self._pipe_in(["sh", "-c", _UNPACK, "sh", target], archive, size)

    async def download(self, remote: str, local: str | os.PathLike[str]) -> None:
        """Copy a remote file to ``local`` (a file path), or a remote dir's contents into ``local``."""
        dest = Path(local)
        with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
            await self._pipe_out(["sh", "-c", _PACK, "sh", remote], archive, remote)
            archive.seek(0)
            with tarfile.open(fileobj=archive, mode="r|") as tar:
                _unpack(tar, dest)

    async def _pipe_in(self, argv: list[str], src: IO[bytes], size: int) -> None:
        """Run ``argv`` with ``src`` on stdin; one RPC when it fits in a chunk."""
        if size <= CHUNK:
            result = await self._exec_run(argv, stdin=src.read())
        else:
            start = await self._access.unary(
                "exec", "start", epb.StartRequest(spec=command_spec(argv)), idempotent=False
            )
            exec_id = start.execution.execution_id
            while chunk := src.read(CHUNK):
                await self._access.unary(
                    "exec", "send_input", epb.SendInputRequest(execution_id=exec_id, data=chunk), idempotent=False
                )
            await self._access.unary(
                "exec", "send_input", epb.SendInputRequest(execution_id=exec_id, close_stdin=True), idempotent=False
            )
            result = await _collect(_attach(self._access, exec_id, {"stdout": 0, "stderr": 0}))
        if not result.ok:
            raise ZeishError(f"upload failed ({result.state} {result.exit_code}): {result.stderr.strip()}")

    async def _pipe_out(self, argv: list[str], sink: IO[bytes], remote: str) -> None:
        """Run ``argv`` and stream its stdout into ``sink``."""
        result = await self._exec_run(argv, sink=sink)
        if result.truncated:
            # Run frames at most 8 MiB; a detached execution keeps all of it for Attach.
            sink.seek(0)
            sink.truncate()
            start = await self._access.unary(
                "exec", "start", epb.StartRequest(spec=command_spec(argv)), idempotent=False
            )
            seen = {"stdout": 0, "stderr": 0}
            result = await _collect(_attach(self._access, start.execution.execution_id, seen), sink)  # type: ignore[arg-type]
        if result.state == "exited" and result.exit_code == _MISSING:
            raise FileNotFoundError(f"{remote} does not exist in the sandbox")
        if not result.ok:
            raise ZeishError(f"download failed ({result.state} {result.exit_code}): {result.stderr.strip()}")

    async def _exec_run(
        self, argv: list[str], *, stdin: bytes | None = None, sink: IO[bytes] | None = None
    ) -> ExecResult:
        spec = command_spec(argv, stdin=stdin)
        events = self._access.server_stream("exec", "run", epb.RunRequest(spec=spec))

        async def converted() -> AsyncIterator[Started | Output | Exited]:
            async for resp in events:
                yield to_event(resp.event)

        return await _collect(converted(), sink)


async def _collect(
    events: AsyncIterator[Started | Output | Exited], sink: IO[bytes] | None = None
) -> ExecResult:
    out, err = bytearray(), bytearray()
    async for ev in events:
        if isinstance(ev, Output):
            if ev.stream == "stdout" and sink is not None:
                sink.write(ev.data)
            else:
                (out if ev.stream == "stdout" else err).extend(ev.data)
        elif isinstance(ev, Exited):
            return ExecResult(ev.exit_code, ev.state, bytes(out), bytes(err), ev.signal, truncated=ev.truncated)
    raise ZeishError("exec stream ended without an exit event", code="unavailable")


def _pack(fileobj: IO[bytes], src: Path, *, arcname: str) -> None:
    def as_root(ti: tarfile.TarInfo) -> tarfile.TarInfo:
        # Host uid/gid mean nothing in the guest; extract as root-owned like `docker cp`.
        ti.uid = ti.gid = 0
        ti.uname = ti.gname = "root"
        return ti

    with tarfile.open(fileobj=fileobj, mode="w|") as tar:
        tar.add(src, arcname=arcname, filter=as_root)


def _unpack(tar: tarfile.TarFile, dest: Path) -> None:
    """Extract a remote archive: a ``.``-rooted dir into ``dest``, a single file as ``dest``."""
    safe = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
    first = True
    for member in tar:
        if first and member.name in (".", "./") and member.isdir():
            dest.mkdir(parents=True, exist_ok=True)
            first = False
            continue
        if first and member.isfile():
            # Single-file archive: the member is the file itself.
            dest.parent.mkdir(parents=True, exist_ok=True)
            src = tar.extractfile(member)
            assert src is not None
            with open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            os.chmod(dest, member.mode & 0o777)
            return
        first = False
        tar.extract(member, dest, **safe)  # type: ignore[arg-type]
