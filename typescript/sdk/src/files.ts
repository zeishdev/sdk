/**
 * Files: the workspace API (`data.v1`, jailed to /workspace) and absolute-path transfer.
 *
 * `upload`/`download` move a file or a directory to or from any absolute path, as root,
 * by transferring a tar archive. Uploads keep the archive in the workspace until it is
 * unpacked, or send it through stdin where the workspace cannot take it. Downloads go
 * through the exec plane, and use a private directory under /tmp and standard Linux tools
 * (mktemp, tar, dd, base64 and a shell). Archive data moves in bounded chunks; downloads
 * spool to a local temporary file.
 *
 * On a system other than Linux, transfers stay in the workspace. Only `tar` runs there, and
 * only for directories.
 */
import { create } from '@bufbuild/protobuf';
import { randomUUID } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, mkdtemp, open, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, posix } from 'node:path';
import {
  ArtifactChangeKind,
  BatchGetDiffRequestSchema,
  GetDiffRequestSchema,
  GetWorkspaceChangesHashRequestSchema,
  ListArtifactsRequestSchema,
  ListStoredArtifactsRequestSchema,
  PersistArtifactsRequestSchema,
  RenamePathRequestSchema,
  RestoreArtifactsRequestSchema,
  type GetDiffResponse,
  FileType,
  ListDirectoryRequestSchema,
  MakeDirectoryRequestSchema,
  ReadFileStreamRequestSchema,
  RemovePathRequestSchema,
  StatPathRequestSchema,
  WriteFileStreamRequestSchema,
  type FileMetadata,
} from './gen/zeish/sandbox/data/v1/data_pb.js';
import { RunRequestSchema, StartRequestSchema } from './gen/zeish/sandbox/exec/v1/exec_pb.js';
import type { DataAccess } from './data-access.js';
import {
  InvalidRequestError,
  NotFoundError,
  PathNotFoundError,
  UnavailableError,
  ZeishError,
} from './errors.js';
import { Execution, collect, commandSpec, toEvent, type ExecResult } from './exec.js';
import { shellQuote } from './shell.js';
import { packPath, rechunk, unpackTo } from './tar.js';

const CHUNK = 1 << 20;
// sandboxd holds one write in memory and refuses more than 64 MiB.
const WRITE = 16 << 20;
const MISSING = 44; // exit code the scripts use for a missing path

// $1 = target directory, $2 = archive in the workspace, where commands start. Extracting as
// root keeps archive modes; owners are root.
const UNPACK = `[ -f "$2" ] || exit ${MISSING}; mkdir -p "$1" && tar -xf "$2" -C "$1"`;
// tar can finish at the archive end marker before SendInput closes stdin, so keep the
// reader alive until EOF while preserving extraction failures.
const UNPACK_STDIN = 'mkdir -p "$1" && tar -xf - -C "$1" && cat >/dev/null';

export interface FileInfo {
  path: string;
  name: string;
  type: 'file' | 'directory' | 'symlink' | 'unknown';
  size: number;
  mode: number;
  modifiedAtMs: number;
}

const TYPES: Partial<Record<FileType, FileInfo['type']>> = {
  [FileType.FILE]: 'file',
  [FileType.DIRECTORY]: 'directory',
  [FileType.SYMLINK]: 'symlink',
};

function info(m: FileMetadata | undefined): FileInfo {
  if (!m) throw new UnavailableError('sandboxd returned no file metadata');
  return {
    path: m.path,
    name: m.name,
    type: TYPES[m.type] ?? 'unknown',
    size: Number(m.sizeBytes),
    mode: m.mode,
    modifiedAtMs: Number(m.modifiedAtUnixMs),
  };
}

/** Fingerprint of a workspace subtree: sha256 over its (path, size, mtime) tuples. */
export interface WorkspaceHash {
  hash: string;
  fileCount: number;
}

export interface FileChange {
  path: string;
  kind: 'added' | 'modified' | 'deleted' | 'unknown';
  size: number;
  modifiedAtMs: number;
}

export interface Diff {
  changes: FileChange[];
  /** True when there was no baseline yet, so every file reports as added. */
  baselineCreated: boolean;
}

export interface ArtifactArchive {
  archivePath: string;
  size: number;
  sha256: string;
}

export interface StoredArtifact {
  name: string;
  size: number;
  createdAtMs: number;
  sha256: string;
}

const CHANGE_KINDS: Record<number, FileChange['kind']> = {
  [ArtifactChangeKind.ADDED]: 'added',
  [ArtifactChangeKind.MODIFIED]: 'modified',
  [ArtifactChangeKind.DELETED]: 'deleted',
};

function diffOf(resp: GetDiffResponse): Diff {
  return {
    changes: resp.changes.map(c => ({
      path: c.path,
      kind: CHANGE_KINDS[c.kind] ?? 'unknown',
      size: Number(c.sizeBytes),
      modifiedAtMs: Number(c.modifiedAtUnixMs),
    })),
    baselineCreated: resp.baselineCreated,
  };
}

export class Files {
  constructor(private readonly access: DataAccess) {}

  // -- workspace API (paths relative to, and jailed in, /workspace) --------------------

  async read(path: string): Promise<Buffer> {
    const parts: Uint8Array[] = [];
    for await (const chunk of this.readStream(path)) parts.push(chunk);
    return Buffer.concat(parts);
  }

  async readText(path: string): Promise<string> {
    return (await this.read(path)).toString('utf8');
  }

  async *readStream(path: string): AsyncGenerator<Uint8Array> {
    const stream = this.access.serverStream('data.read_file_stream', (plane, o) =>
      plane.data.readFileStream(create(ReadFileStreamRequestSchema, { path }), o)
    );
    for await (const resp of stream) {
      if (resp.data.length) yield resp.data;
      if (resp.eof) return;
    }
  }

  async write(
    path: string,
    data: Uint8Array | string,
    options: { mode?: number } = {}
  ): Promise<FileInfo> {
    const bytes = typeof data === 'string' ? new TextEncoder().encode(data) : data;
    return this.writeBytes(path, bytes, options.mode ?? 0, false);
  }

  private async writeBytes(
    path: string,
    bytes: Uint8Array,
    mode: number,
    append: boolean
  ): Promise<FileInfo> {
    async function* requests() {
      for (let off = 0; off < Math.max(bytes.length, 1); off += CHUNK) {
        yield create(WriteFileStreamRequestSchema, {
          path,
          data: bytes.subarray(off, off + CHUNK),
          offset: BigInt(off),
          eof: off + CHUNK >= bytes.length,
          createParents: true,
          append,
          mode,
        });
      }
    }
    const resp = await this.access.clientStream('data.write_file_stream', (plane, o) =>
      plane.data.writeFileStream(requests(), o)
    );
    return info(resp.metadata);
  }

  async list(path = '.', options: { recursive?: boolean } = {}): Promise<FileInfo[]> {
    const resp = await this.access.unary(
      'data.list_directory',
      (plane, o) =>
        plane.data.listDirectory(
          create(ListDirectoryRequestSchema, { path, recursive: options.recursive ?? false }),
          o
        ),
      { idempotent: true }
    );
    return resp.entries.map(info);
  }

  async stat(path: string): Promise<FileInfo> {
    const resp = await this.access.unary(
      'data.stat_path',
      (plane, o) => plane.data.statPath(create(StatPathRequestSchema, { path }), o),
      { idempotent: true }
    );
    return info(resp.metadata);
  }

  /** Move or rename a path inside the workspace. */
  async rename(
    source: string,
    destination: string,
    options: { overwrite?: boolean } = {}
  ): Promise<FileInfo> {
    const resp = await this.access.unary(
      'data.rename_path',
      (plane, o) =>
        plane.data.renamePath(
          create(RenamePathRequestSchema, {
            sourcePath: source,
            destinationPath: destination,
            overwrite: options.overwrite ?? false,
          }),
          o
        ),
      { idempotent: false }
    );
    return info(resp.metadata);
  }

  /** A cheap fingerprint to tell whether a subtree changed (empty path: the whole workspace). */
  async changesHash(path = ''): Promise<WorkspaceHash> {
    const resp = await this.access.unary(
      'data.get_workspace_changes_hash',
      (plane, o) =>
        plane.data.getWorkspaceChangesHash(
          create(GetWorkspaceChangesHashRequestSchema, { path }),
          o
        ),
      { idempotent: true }
    );
    return { hash: resp.hash, fileCount: Number(resp.fileCount) };
  }

  /**
   * Changes since the stored baseline. `refreshBaseline` replaces the baseline with the
   * current tree afterwards.
   */
  async diff(path = '', options: { refreshBaseline?: boolean } = {}): Promise<Diff> {
    const refreshBaseline = options.refreshBaseline ?? false;
    const resp = await this.access.unary(
      'data.get_diff',
      (plane, o) => plane.data.getDiff(create(GetDiffRequestSchema, { path, refreshBaseline }), o),
      { idempotent: !refreshBaseline }
    );
    return diffOf(resp);
  }

  async batchDiff(
    paths: string[],
    options: { refreshBaseline?: boolean } = {}
  ): Promise<Record<string, Diff>> {
    const refreshBaseline = options.refreshBaseline ?? false;
    const resp = await this.access.unary(
      'data.batch_get_diff',
      (plane, o) =>
        plane.data.batchGetDiff(create(BatchGetDiffRequestSchema, { paths, refreshBaseline }), o),
      { idempotent: !refreshBaseline }
    );
    return Object.fromEntries(Object.entries(resp.results).map(([p, d]) => [p, diffOf(d)]));
  }

  async exists(path: string): Promise<boolean> {
    try {
      await this.stat(path);
      return true;
    } catch (error) {
      if (error instanceof NotFoundError) return false;
      throw error;
    }
  }

  async mkdir(path: string): Promise<FileInfo> {
    const resp = await this.access.unary(
      'data.make_directory',
      (plane, o) =>
        plane.data.makeDirectory(create(MakeDirectoryRequestSchema, { path, parents: true }), o),
      { idempotent: true }
    );
    return info(resp.metadata);
  }

  async remove(path: string, options: { recursive?: boolean } = {}): Promise<boolean> {
    const resp = await this.access.unary(
      'data.remove_path',
      (plane, o) =>
        plane.data.removePath(
          create(RemovePathRequestSchema, { path, recursive: options.recursive ?? false }),
          o
        ),
      { idempotent: true }
    );
    return resp.removed;
  }

  // -- transfer (any absolute path, as root) --------------------------------------------

  /** Copy a local file or directory to a remote path. */
  async upload(local: string, remote: string): Promise<void> {
    const st = await stat(local); // ENOENT surfaces as the native error
    if (!this.access.isLinux) return this.uploadToWorkspace(local, st.isDirectory(), remote);
    const trimmed = remote.replace(/\/+$/, '');
    const target = st.isDirectory() ? remote : posix.dirname(trimmed) || '/';
    const pack = () => packPath(local, st.isDirectory() ? '.' : posix.basename(trimmed));
    const result =
      (await this.unpackFromWorkspace(pack(), target)) ??
      (await this.pipeIn(['sh', '-c', UNPACK_STDIN, 'sh', target], pack()));
    if (!result.ok) {
      throw new ZeishError(
        `upload failed (${result.state} ${result.exitCode}): ${result.stderr.trim()}`
      );
    }
  }

  /** Copy a remote file or directory to a local path. */
  async download(remote: string, local: string): Promise<void> {
    if (!this.access.isLinux) return this.downloadFromWorkspace(remote, local);
    await this.downloadArchive(sink => this.pipeOut(remote, sink), local);
  }

  private async uploadToWorkspace(
    local: string,
    isDirectory: boolean,
    remote: string
  ): Promise<void> {
    if (!isDirectory) return this.writeFrom(remote, createReadStream(local));
    await this.mkdir(remote);
    const name = `.zeish-upload-${randomUUID()}.tar`;
    let result: ExecResult;
    try {
      await this.writeFrom(name, packPath(local, '.'));
      result = await this.execRun(['tar', '-xf', name, '-C', remote]);
    } finally {
      await this.discard(name);
    }
    if (!result.ok) {
      throw new ZeishError(
        `upload failed (${result.state} ${result.exitCode}): ${result.stderr.trim()}`
      );
    }
  }

  private async downloadFromWorkspace(remote: string, local: string): Promise<void> {
    const save = async (path: string, sink: (data: Uint8Array) => Promise<void>) => {
      for await (const chunk of this.readStream(path)) await sink(chunk);
    };
    const info = await this.stat(remote).catch((error: unknown) => {
      if (!(error instanceof NotFoundError)) throw error;
      throw new PathNotFoundError(`${remote} does not exist in the sandbox`);
    });
    if (info.type !== 'directory') {
      await mkdir(dirname(local), { recursive: true });
      const file = await open(local, 'w');
      try {
        await save(remote, data => file.writeFile(data));
      } finally {
        await file.close();
      }
      return;
    }
    const name = `.zeish-download-${randomUUID()}.tar`;
    try {
      // pax keeps every file name. The archive itself may be inside `remote`.
      const args = ['--format=pax', `--exclude=${name}`, '-cf', name, '-C', remote, '.'];
      const result = await this.execRun(['tar', ...args]);
      if (!result.ok) {
        throw new ZeishError(
          `download failed (${result.state} ${result.exitCode}): ${result.stderr.trim()}`
        );
      }
      await this.downloadArchive(sink => save(name, sink), local);
    } finally {
      await this.discard(name);
    }
  }

  /** Spool the archive that `fetch` delivers to a local file, then unpack it. */
  private async downloadArchive(
    fetch: (sink: (data: Uint8Array) => Promise<void>) => Promise<void>,
    local: string
  ): Promise<void> {
    const dir = await mkdtemp(join(tmpdir(), 'zeish-download-'));
    const archive = join(dir, 'archive.tar');
    try {
      const sink = await open(archive, 'w');
      try {
        await fetch(data => sink.writeFile(data));
      } finally {
        await sink.close();
      }
      await unpackTo(archive, local);
    } finally {
      await rm(dir, { recursive: true, force: true });
    }
  }

  /**
   * Store the archive in the workspace and unpack it. `undefined` where the workspace cannot
   * take it: it may be full, read-only, or mounted only after the archive was written.
   */
  private async unpackFromWorkspace(
    archive: AsyncIterable<Uint8Array>,
    target: string
  ): Promise<ExecResult | undefined> {
    const name = `.zeish-upload-${randomUUID()}.tar`;
    try {
      try {
        await this.writeFrom(name, archive, 0o600);
      } catch (error) {
        if (error instanceof ZeishError) return undefined;
        throw error;
      }
      const result = await this.execRun(['sh', '-c', UNPACK, 'sh', target, name]);
      return result.exitCode === MISSING ? undefined : result;
    } finally {
      await this.discard(name);
    }
  }

  /** Write a workspace file of any size and check that all of it arrived. */
  private async writeFrom(
    path: string,
    source: AsyncIterable<Uint8Array>,
    mode = 0
  ): Promise<void> {
    let sent = 0;
    const send = async (piece: Uint8Array) => {
      const { size } = await this.writeBytes(path, piece, mode, sent > 0);
      sent += piece.length;
      if (size !== sent) throw new ZeishError(`${path} has ${size} bytes after writing ${sent}`);
    };
    for await (const piece of rechunk(source, WRITE)) await send(piece);
    if (!sent) await send(new Uint8Array());
  }

  /** Run `argv` with stdin sent through the detached execution RPCs. */
  private async pipeIn(argv: string[], source: AsyncIterable<Uint8Array>): Promise<ExecResult> {
    const started = await this.access.unary(
      'exec.start',
      (plane, o) => plane.exec.start(create(StartRequestSchema, { spec: commandSpec(argv) }), o),
      { idempotent: false }
    );
    const execution = new Execution(this.access, started.execution!.executionId);
    try {
      for await (const chunk of rechunk(source, CHUNK)) await execution.sendInput(chunk);
      await execution.closeStdin();
      return await collect(execution.attach());
    } catch (error) {
      if (!(error instanceof InvalidRequestError)) throw error;
      // The command ended before it had everything. Its own error says why.
      const result = await execution.wait({ timeoutMs: 5000 });
      if (result.ok || result.state === 'running') throw error;
      return result;
    }
  }

  /** Remove a temporary file without hiding the error that ended the transfer. */
  private async discard(path: string): Promise<void> {
    try {
      await this.remove(path);
    } catch (error) {
      if (!(error instanceof ZeishError)) throw error;
    }
  }

  /** Pack remotely, then read bounded base64 chunks below Run's output cap. */
  private async pipeOut(remote: string, sink: (data: Buffer) => Promise<void>): Promise<void> {
    const trimmed = remote.replace(/\/+$/, '');
    const parent = posix.dirname(trimmed) || '/';
    const stageResult = await this.execRun(['mktemp', '-d', '/tmp/zeish-download.XXXXXXXXXX']);
    const stage = stageResult.stdout.trim();
    const stageName = posix.basename(stage);
    if (
      !stageResult.ok ||
      stageResult.truncated ||
      posix.dirname(stage) !== '/tmp' ||
      !stageName.startsWith('zeish-download.')
    ) {
      throw new UnavailableError('could not create a temporary directory for download');
    }

    const archivePath = posix.join(stage, 'archive.tar');
    const qArchive = shellQuote(archivePath);
    const qRemote = shellQuote(remote);
    const qParent = shellQuote(parent);
    const qName = shellQuote(posix.basename(trimmed));
    // Downloads of /tmp or / can contain the temporary directory itself.
    const excludeStage = shellQuote(`--exclude=${stageName}`);
    const packScript =
      `if [ -d ${qRemote} ]; then tar ${excludeStage} -cf ${qArchive} -C ${qRemote} .; ` +
      `elif [ -e ${qRemote} ]; then tar -cf ${qArchive} -C ${qParent} -- ${qName}; ` +
      `else echo 'no such file or directory' >&2; exit ${MISSING}; fi`;
    try {
      const packed = await this.execRun(['sh', '-c', packScript]);
      if (packed.state === 'exited' && packed.exitCode === MISSING) {
        throw new PathNotFoundError(`${remote} does not exist in the sandbox`);
      }
      if (!packed.ok) {
        throw new ZeishError(
          `download pack failed (${packed.state} ${packed.exitCode}): ${packed.stderr.trim()}`
        );
      }

      const sized = await this.execRun(['sh', '-c', `wc -c < ${qArchive}`]);
      if (!sized.ok || sized.truncated)
        throw new UnavailableError('could not read the packed archive size');
      const size = Number.parseInt(sized.stdout.trim(), 10);
      if (!Number.isSafeInteger(size) || size < 0)
        throw new UnavailableError('could not read the packed archive size');
      for (let offset = 0; offset < size; offset += CHUNK) {
        const script =
          `dd if=${qArchive} bs=${CHUNK} skip=${offset / CHUNK} count=1 ` +
          `2>/dev/null | base64 | tr -d '\\r\\n'`;
        const chunk = await this.execRun(['sh', '-c', script]);
        if (!chunk.ok || chunk.truncated) {
          throw new UnavailableError(`download chunk at offset ${offset} failed or was truncated`);
        }
        const text = Buffer.from(chunk.stdoutBytes).toString('latin1');
        if (text.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(text)) {
          throw new UnavailableError(`download chunk at offset ${offset} was not valid base64`);
        }
        const data = Buffer.from(text, 'base64');
        const expected = Math.min(CHUNK, size - offset);
        if (data.length !== expected) {
          throw new UnavailableError(
            `download chunk at offset ${offset} contained ${data.length} bytes; expected ${expected}`
          );
        }
        await sink(data);
      }
    } finally {
      try {
        await this.execRun([
          'sh',
          '-c',
          'rm -f -- "$1" && rmdir -- "$2"',
          'sh',
          archivePath,
          stage,
        ]);
      } catch (error) {
        if (!(error instanceof ZeishError)) throw error;
      }
    }
  }

  private execRun(argv: string[]): Promise<ExecResult> {
    const spec = commandSpec(argv);
    const access = this.access;
    async function* events() {
      for await (const resp of access.serverStream('exec.run', (plane, o) =>
        plane.exec.run(create(RunRequestSchema, { spec }), o)
      )) {
        yield toEvent(resp.event!);
      }
    }
    return collect(events());
  }
}

/** `sandbox.artifacts`: named archives of workspace files kept by the sandbox. */
export class Artifacts {
  constructor(private readonly access: DataAccess) {}

  /** Files of a workspace subtree (empty path: the whole workspace). */
  async list(path = ''): Promise<FileInfo[]> {
    const resp = await this.access.unary(
      'data.list_artifacts',
      (plane, o) => plane.data.listArtifacts(create(ListArtifactsRequestSchema, { path }), o),
      { idempotent: true }
    );
    return resp.entries.map(info);
  }

  /** Archive workspace paths (default: all of it) under `name` (no path separators). */
  async persist(name: string, paths: string[] = []): Promise<ArtifactArchive> {
    const resp = await this.access.unary(
      'data.persist_artifacts',
      (plane, o) =>
        plane.data.persistArtifacts(create(PersistArtifactsRequestSchema, { name, paths }), o),
      { idempotent: false }
    );
    return { archivePath: resp.archivePath, size: Number(resp.sizeBytes), sha256: resp.sha256 };
  }

  /** Unpack a stored archive into a workspace directory; returns the file count. */
  async restore(name: string, destination = ''): Promise<number> {
    const resp = await this.access.unary(
      'data.restore_artifacts',
      (plane, o) =>
        plane.data.restoreArtifacts(
          create(RestoreArtifactsRequestSchema, { name, destination }),
          o
        ),
      { idempotent: false }
    );
    return Number(resp.fileCount);
  }

  async stored(): Promise<StoredArtifact[]> {
    const resp = await this.access.unary(
      'data.list_stored_artifacts',
      (plane, o) => plane.data.listStoredArtifacts(create(ListStoredArtifactsRequestSchema), o),
      { idempotent: true }
    );
    return resp.artifacts.map(a => ({
      name: a.name,
      size: Number(a.sizeBytes),
      createdAtMs: Number(a.createdAtUnixMs),
      sha256: a.sha256,
    }));
  }
}
