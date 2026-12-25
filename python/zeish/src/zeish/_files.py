"""Files: the workspace API (``data.v1``, jailed to /workspace) and absolute-path transfer.

``upload``/``download`` move a file or a directory to or from any absolute path, as root,
by transferring a tar archive. Uploads keep the archive in the workspace until it is
unpacked, or send it through stdin where the workspace cannot take it. Downloads go
through the exec plane, and use a private directory under ``/tmp`` and standard Linux
tools (``mktemp``, ``tar``, ``dd``, ``base64``, and a shell). Archive data is transferred in
bounded chunks and spools to disk past 8 MiB.

On Windows, both directions keep a file or an archive in the workspace, and ``cmd.exe`` and
``tar`` move it to or from its place.
"""

from __future__ import annotations

import asyncio
import base64
import os
import posixpath
import shlex
import shutil
import tarfile
import tempfile
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import IO, TYPE_CHECKING

from zeish._errors import (
    InvalidRequestError,
    NotFoundError,
    PathNotFoundError,
    UnavailableError,
    ZeishError,
)
from zeish._exec import (
    AsyncExecution,
    Command,
    ExecResult,
    Exited,
    Output,
    Started,
    command_spec,
    to_event,
)
from zeish._spec import CHUNK_BYTES, UPLOAD_WRITE_BYTES
from zeish.sandbox.data.v1 import data_pb2 as dpb
from zeish.sandbox.exec.v1 import exec_pb2 as epb

if TYPE_CHECKING:
    from zeish._sandbox import _DataAccess

_SPOOL = 8 << 20
_MISSING = 44  # exit code the scripts use for a missing path

# $1 = target directory, $2 = archive in the workspace, where commands start. Extracting as
# root keeps archive modes; owners are root (see _pack).
_UNPACK = f'[ -f "$2" ] || exit {_MISSING}; mkdir -p "$1" && tar -xf "$2" -C "$1"'
# tar can finish at the archive end marker before SendInput closes stdin.
# Keep the FIFO reader alive until EOF, while preserving extraction failures.
_UNPACK_STDIN = 'mkdir -p "$1" && tar -xf - -C "$1" && cat >/dev/null'

_IS_FILE = 43  # exit code of _FETCH_WINDOWS for a file, which it copies as it is
# By its full path, because cmd.exe looks for a program in the current folder first.
_TAR = r'"%SystemRoot%\System32\tar.exe"'
# Copies %ZEISH_PATH% to %ZEISH_COPY% in the workspace, where commands start: a directory as an
# archive, which may be inside that directory. cmd.exe fills in %CD% before it runs the line.
# pax keeps every file name.
_FETCH_WINDOWS = (
    rf'if exist "%ZEISH_PATH%\" (cd /d "%ZEISH_PATH%" && {_TAR} --format=pax '
    r'"--exclude=%ZEISH_COPY%" -cf "%CD%\%ZEISH_COPY%" .) '
    r'else if exist "%ZEISH_PATH%" (copy /b /y "%ZEISH_PATH%" "%ZEISH_COPY%" >nul '
    f"&& exit {_IS_FILE}) else exit {_MISSING}"
)
# Unpacks %ZEISH_COPY% below %ZEISH_ROOT%. tar would replace a file that is in the way of a
# folder, so mkdir makes the folder first and fails there.
_UNPACK_WINDOWS = (
    r'mkdir "%ZEISH_DIR%" 2>nul & if exist "%ZEISH_DIR%\" '
    rf'({_TAR} -xPf "%ZEISH_COPY%" -C "%ZEISH_ROOT%") '
    r'else (echo cannot create the folder "%ZEISH_DIR%" 1>&2& exit 1)'
)


@dataclass(frozen=True)
class FileInfo:
    path: str
    name: str
    type: str  # "file" | "directory" | "symlink" | "unknown"
    size: int
    mode: int
    modified_at_ms: int


@dataclass(frozen=True)
class WorkspaceHash:
    """Fingerprint of a workspace subtree: sha256 over its (path, size, mtime) tuples."""

    hash: str
    file_count: int


@dataclass(frozen=True)
class FileChange:
    path: str
    kind: str  # "added" | "modified" | "deleted"
    size: int
    modified_at_ms: int


@dataclass(frozen=True)
class Diff:
    changes: list[FileChange]
    # True when there was no baseline yet, so every file reports as added.
    baseline_created: bool


@dataclass(frozen=True)
class ArtifactArchive:
    archive_path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class StoredArtifact:
    name: str
    size: int
    created_at_ms: int
    sha256: str


_TYPES = {
    dpb.FILE_TYPE_FILE: "file",
    dpb.FILE_TYPE_DIRECTORY: "directory",
    dpb.FILE_TYPE_SYMLINK: "symlink",
}


_CHANGES = {
    dpb.ARTIFACT_CHANGE_KIND_ADDED: "added",
    dpb.ARTIFACT_CHANGE_KIND_MODIFIED: "modified",
    dpb.ARTIFACT_CHANGE_KIND_DELETED: "deleted",
}


def _diff(resp: dpb.GetDiffResponse) -> Diff:
    return Diff(
        [
            FileChange(c.path, _CHANGES.get(c.kind, "unknown"), c.size_bytes, c.modified_at_unix_ms)
            for c in resp.changes
        ],
        resp.baseline_created,
    )


def _info(m: dpb.FileMetadata) -> FileInfo:
    return FileInfo(
        m.path, m.name, _TYPES.get(m.type, "unknown"), m.size_bytes, m.mode, m.modified_at_unix_ms
    )


class AsyncFiles:
    """``sandbox.files``."""

    def __init__(self, access: _DataAccess) -> None:
        self._access = access

    # -- workspace API (paths relative to, and jailed in, /workspace) ----------------

    async def read(self, path: str) -> bytes:
        out = bytearray()
        async with aclosing(self.read_stream(path)) as chunks:
            async for chunk in chunks:
                out += chunk
        return bytes(out)

    async def read_text(self, path: str) -> str:
        """A workspace file decoded as UTF-8."""
        return (await self.read(path)).decode("utf-8", errors="replace")

    async def read_stream(self, path: str) -> AsyncGenerator[bytes, None]:
        req = dpb.ReadFileStreamRequest(path=path)
        async with aclosing(self._access.server_stream("data", "read_file_stream", req)) as resps:
            async for resp in resps:
                if resp.data:
                    yield resp.data
                if resp.eof:
                    return

    async def write(self, path: str, data: bytes, *, mode: int = 0) -> FileInfo:
        return await self._write(path, data, mode=mode)

    async def _write(
        self, path: str, data: bytes, *, mode: int = 0, append: bool = False
    ) -> FileInfo:
        async def chunks() -> AsyncIterator[dpb.WriteFileStreamRequest]:
            for off in range(0, max(len(data), 1), CHUNK_BYTES):
                piece = data[off : off + CHUNK_BYTES]
                yield dpb.WriteFileStreamRequest(
                    path=path,
                    data=piece,
                    offset=off,
                    eof=off + CHUNK_BYTES >= len(data),
                    create_parents=True,
                    append=append,
                    mode=mode,
                )

        resp = await self._access.client_stream("data", "write_file_stream", chunks)
        return _info(resp.metadata)

    async def list(self, path: str = ".", *, recursive: bool = False) -> list[FileInfo]:
        resp = await self._access.unary(
            "data",
            "list_directory",
            dpb.ListDirectoryRequest(path=path, recursive=recursive),
        )
        return [_info(m) for m in resp.entries]

    async def stat(self, path: str) -> FileInfo:
        resp = await self._access.unary("data", "stat_path", dpb.StatPathRequest(path=path))
        return _info(resp.metadata)

    async def rename(self, source: str, destination: str, *, overwrite: bool = False) -> FileInfo:
        """Move or rename a path inside the workspace."""
        resp = await self._access.unary(
            "data",
            "rename_path",
            dpb.RenamePathRequest(
                source_path=source, destination_path=destination, overwrite=overwrite
            ),
        )
        return _info(resp.metadata)

    async def changes_hash(self, path: str = "") -> WorkspaceHash:
        """A cheap fingerprint to tell whether a subtree changed (empty path: the whole
        workspace)."""
        resp = await self._access.unary(
            "data",
            "get_workspace_changes_hash",
            dpb.GetWorkspaceChangesHashRequest(path=path),
        )
        return WorkspaceHash(resp.hash, resp.file_count)

    async def diff(self, path: str = "", *, refresh_baseline: bool = False) -> Diff:
        """Changes since the stored baseline. ``refresh_baseline`` replaces the baseline with
        the current tree afterwards."""
        resp = await self._access.unary(
            "data",
            "get_diff",
            dpb.GetDiffRequest(path=path, refresh_baseline=refresh_baseline),
            retry=not refresh_baseline,
        )
        return _diff(resp)

    async def batch_diff(
        self, paths: list[str], *, refresh_baseline: bool = False
    ) -> dict[str, Diff]:
        resp = await self._access.unary(
            "data",
            "batch_get_diff",
            dpb.BatchGetDiffRequest(paths=paths, refresh_baseline=refresh_baseline),
            retry=not refresh_baseline,
        )
        return {path: _diff(result) for path, result in resp.results.items()}

    async def exists(self, path: str) -> bool:
        try:
            await self.stat(path)
            return True
        except NotFoundError:
            return False

    async def mkdir(self, path: str) -> FileInfo:
        resp = await self._access.unary(
            "data",
            "make_directory",
            dpb.MakeDirectoryRequest(path=path, parents=True),
        )
        return _info(resp.metadata)

    async def remove(self, path: str, *, recursive: bool = False) -> bool:
        resp = await self._access.unary(
            "data",
            "remove_path",
            dpb.RemovePathRequest(path=path, recursive=recursive),
        )
        return resp.removed

    # -- transfer (any absolute path, as root) ----------------------------------------

    async def upload(self, local: str | os.PathLike[str], remote: str) -> None:
        """Copy a local file or directory to a remote path."""
        src = Path(local)
        if not await asyncio.to_thread(src.exists):
            raise FileNotFoundError(src)
        if not self._access.is_linux:
            return await self._upload_to_windows(src, remote)
        with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
            if await asyncio.to_thread(src.is_dir):
                _pack(archive, src, arcname=".")
                target = remote
            else:
                _pack(archive, src, arcname=posixpath.basename(remote.rstrip("/")))
                target = posixpath.dirname(remote.rstrip("/")) or "/"
            archive.seek(0)
            result = await self._unpack_from_workspace(archive, target)
            if result is None:
                archive.seek(0)
                result = await self._pipe_in(["sh", "-c", _UNPACK_STDIN, "sh", target], archive)
        if not result.ok:
            raise ZeishError(
                f"upload failed ({result.state} {result.exit_code}): {result.stderr.strip()}"
            )

    async def download(self, remote: str, local: str | os.PathLike[str]) -> None:
        """Copy a remote file or directory to a local path."""
        dest = Path(local)
        if not self._access.is_linux:
            return await self._download_from_windows(remote, dest)
        with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
            await self._pipe_out(archive, remote)
            archive.seek(0)
            with tarfile.open(fileobj=archive, mode="r|") as tar:
                _unpack(tar, dest)

    async def _upload_to_windows(self, src: Path, remote: str) -> None:
        path = PureWindowsPath(remote)
        # The archive names the whole path below the drive.
        inside = path.relative_to(path.anchor).as_posix()
        root = PureWindowsPath(path.anchor).as_posix()
        name = f".zeish-upload-{uuid.uuid4().hex}.tar"
        source = await asyncio.to_thread(src.resolve)
        folder = path if await asyncio.to_thread(source.is_dir) else path.parent
        env = {"ZEISH_DIR": str(folder), "ZEISH_COPY": name, "ZEISH_ROOT": root}
        try:
            with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
                _pack(archive, source, arcname=inside)
                archive.seek(0)
                await self._write_from(name, archive)
            # Without -P, tar refuses to go through a link on the way.
            result = await self._exec_run(_UNPACK_WINDOWS, env)
        finally:
            await self._discard(name)
        if not result.ok:
            raise ZeishError(
                f"upload failed ({result.state} {result.exit_code}): {result.stderr.strip()}"
            )

    async def _download_from_windows(self, remote: str, dest: Path) -> None:
        name = f".zeish-download-{uuid.uuid4().hex}.tar"
        env = {"ZEISH_PATH": str(PureWindowsPath(remote)), "ZEISH_COPY": name}
        try:
            result = await self._exec_run(_FETCH_WINDOWS, env)
            if result.state == "exited" and result.exit_code == _MISSING:
                raise PathNotFoundError(f"{remote} does not exist in the sandbox")
            if result.state == "exited" and result.exit_code == _IS_FILE:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with await asyncio.to_thread(open, dest, "wb") as file:
                    return await self._read_into(name, file)
            if not result.ok:
                raise ZeishError(
                    f"download failed ({result.state} {result.exit_code}): {result.stderr.strip()}"
                )
            with tempfile.SpooledTemporaryFile(max_size=_SPOOL) as archive:
                await self._read_into(name, archive)
                archive.seek(0)
                with tarfile.open(fileobj=archive, mode="r|") as tar:
                    _unpack(tar, dest)
        finally:
            await self._discard(name)

    async def _read_into(self, path: str, sink: IO[bytes]) -> None:
        async with aclosing(self.read_stream(path)) as chunks:
            async for chunk in chunks:
                sink.write(chunk)

    async def _unpack_from_workspace(self, archive: IO[bytes], target: str) -> ExecResult | None:
        """Store the archive in the workspace and unpack it. ``None`` where the workspace cannot
        take it: it may be full, read-only, or mounted only after the archive was written."""
        name = f".zeish-upload-{uuid.uuid4().hex}.tar"
        try:
            try:
                await self._write_from(name, archive, mode=0o600)
            except ZeishError:
                return None
            result = await self._exec_run(["sh", "-c", _UNPACK, "sh", target, name])
        finally:
            await self._discard(name)
        return None if result.exit_code == _MISSING else result

    async def _write_from(self, path: str, src: IO[bytes], *, mode: int = 0) -> None:
        """Write a workspace file of any size and check that all of it arrived."""
        sent = 0
        while True:
            data = await asyncio.to_thread(src.read, UPLOAD_WRITE_BYTES)
            info = await self._write(path, data, mode=mode, append=sent > 0)
            sent += len(data)
            if info.size != sent:
                raise ZeishError(f"{path} has {info.size} bytes after writing {sent}")
            if len(data) < UPLOAD_WRITE_BYTES:
                return

    async def _pipe_in(self, argv: list[str], src: IO[bytes]) -> ExecResult:
        """Run ``argv`` with stdin sent through the detached execution RPCs."""
        start = await self._access.unary("exec", "start", epb.StartRequest(spec=command_spec(argv)))
        execution = AsyncExecution(self._access, start.execution.execution_id)
        try:
            while chunk := src.read(CHUNK_BYTES):
                await execution.send_input(chunk)
            await execution.close_stdin()
        except InvalidRequestError:
            # The command ended before it had everything. Its own error says why.
            result = await execution.wait(timeout=5)
            if result.ok or result.state == "running":
                raise
            return result
        async with aclosing(execution.attach()) as events:
            return await _collect(events)

    async def _discard(self, path: str) -> None:
        """Remove a temporary file without hiding the error that ended the transfer."""
        try:
            await self.remove(path)
        except ZeishError:
            pass

    async def _pipe_out(self, sink: IO[bytes], remote: str) -> None:
        """Pack remotely, then read bounded base64 chunks below Run's output cap."""
        parent = posixpath.dirname(remote.rstrip("/")) or "/"
        stage_result = await self._exec_run(["mktemp", "-d", "/tmp/zeish-download.XXXXXXXXXX"])
        stage = stage_result.stdout.strip()
        stage_name = posixpath.basename(stage)
        if (
            not stage_result.ok
            or stage_result.truncated
            or posixpath.dirname(stage) != "/tmp"
            or not stage_name.startswith("zeish-download.")
        ):
            raise UnavailableError("could not create a temporary directory for download")

        archive_path = posixpath.join(stage, "archive.tar")
        quoted_archive = shlex.quote(archive_path)
        quoted_remote = shlex.quote(remote)
        quoted_parent = shlex.quote(parent)
        quoted_name = shlex.quote(posixpath.basename(remote.rstrip("/")))
        # Downloads of /tmp or / can contain the temporary directory itself.
        exclude_stage = shlex.quote(f"--exclude={stage_name}")
        pack_script = (
            f"if [ -d {quoted_remote} ]; then tar {exclude_stage} -cf {quoted_archive} "
            f"-C {quoted_remote} .; "
            f"elif [ -e {quoted_remote} ]; then tar -cf {quoted_archive} "
            f"-C {quoted_parent} -- {quoted_name}; "
            f"else echo 'no such file or directory' >&2; exit {_MISSING}; fi"
        )
        try:
            result = await self._exec_run(["sh", "-c", pack_script])
            if result.state == "exited" and result.exit_code == _MISSING:
                raise PathNotFoundError(f"{remote} does not exist in the sandbox")
            if not result.ok:
                raise ZeishError(
                    f"download pack failed ({result.state} {result.exit_code}): "
                    f"{result.stderr.strip()}"
                )

            size_result = await self._exec_run(["sh", "-c", f"wc -c < {quoted_archive}"])
            if not size_result.ok or size_result.truncated:
                raise UnavailableError("could not read the packed archive size")
            size = int(size_result.stdout.strip())
            for offset in range(0, size, CHUNK_BYTES):
                chunk_script = (
                    f"dd if={quoted_archive} bs={CHUNK_BYTES} skip={offset // CHUNK_BYTES} count=1 "
                    "2>/dev/null | base64 | tr -d '\\r\\n'"
                )
                chunk_result = await self._exec_run(["sh", "-c", chunk_script])
                if not chunk_result.ok or chunk_result.truncated:
                    raise UnavailableError(
                        f"download chunk at offset {offset} failed or was truncated"
                    )
                try:
                    data = base64.b64decode(chunk_result.stdout_bytes, validate=True)
                except ValueError as err:
                    raise UnavailableError(
                        f"download chunk at offset {offset} was not valid base64"
                    ) from err
                expected = min(CHUNK_BYTES, size - offset)
                if len(data) != expected:
                    raise UnavailableError(
                        f"download chunk at offset {offset} contained {len(data)} bytes; "
                        f"expected {expected}"
                    )
                sink.write(data)
        finally:
            try:
                await self._exec_run(
                    ["sh", "-c", 'rm -f -- "$1" && rmdir -- "$2"', "sh", archive_path, stage]
                )
            except ZeishError:
                pass

    async def _exec_run(self, cmd: Command, env: dict[str, str] | None = None) -> ExecResult:
        spec = command_spec(cmd, env=env)
        async with aclosing(
            self._access.server_stream("exec", "run", epb.RunRequest(spec=spec))
        ) as resps:
            return await _collect(to_event(resp.event) async for resp in resps)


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
            return ExecResult(
                ev.exit_code, ev.state, bytes(out), bytes(err), ev.signal, truncated=ev.truncated
            )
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


class AsyncArtifacts:
    """``sandbox.artifacts``: named archives of workspace files kept by the sandbox."""

    def __init__(self, access: _DataAccess) -> None:
        self._access = access

    async def list(self, path: str = "") -> list[FileInfo]:
        """Files of a workspace subtree (empty path: the whole workspace)."""
        resp = await self._access.unary(
            "data", "list_artifacts", dpb.ListArtifactsRequest(path=path)
        )
        return [_info(m) for m in resp.entries]

    async def persist(self, name: str, paths: list[str] | None = None) -> ArtifactArchive:
        """Archive workspace paths (default: all of it) under ``name`` (no path separators)."""
        resp = await self._access.unary(
            "data",
            "persist_artifacts",
            dpb.PersistArtifactsRequest(name=name, paths=paths or []),
        )
        return ArtifactArchive(resp.archive_path, resp.size_bytes, resp.sha256)

    async def restore(self, name: str, destination: str = "") -> int:
        """Unpack a stored archive into a workspace directory; returns the file count."""
        resp = await self._access.unary(
            "data",
            "restore_artifacts",
            dpb.RestoreArtifactsRequest(name=name, destination=destination),
        )
        return resp.file_count

    async def stored(self) -> list[StoredArtifact]:
        resp = await self._access.unary(
            "data", "list_stored_artifacts", dpb.ListStoredArtifactsRequest()
        )
        return [
            StoredArtifact(a.name, a.size_bytes, a.created_at_unix_ms, a.sha256)
            for a in resp.artifacts
        ]
