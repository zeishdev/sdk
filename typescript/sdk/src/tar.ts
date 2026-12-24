/** Tar packing and unpacking for upload()/download(). Streams; never buffers an archive. */
import { createReadStream, createWriteStream } from 'node:fs';
import { chmod, lstat, mkdir, readdir, readlink, symlink } from 'node:fs/promises';
import { dirname, join, resolve, sep } from 'node:path';
import { posix } from 'node:path';
import type { Readable } from 'node:stream';
import tar from 'tar-stream';
import { ZeishError } from './errors.js';

/**
 * Pack `src` (a file or a directory tree) as a tar stream. Host uid/gid mean nothing in
 * the guest, so every entry is root-owned, like `docker cp`.
 */
export function packPath(src: string, arcname: string): AsyncIterable<Uint8Array> {
  const pack = tar.pack();
  void (async () => {
    try {
      await addEntry(pack, src, arcname);
      pack.finalize();
    } catch (error) {
      pack.destroy(error as Error);
    }
  })();
  return pack as unknown as AsyncIterable<Uint8Array>;
}

async function addEntry(pack: tar.Pack, path: string, name: string): Promise<void> {
  const st = await lstat(path);
  const base = {
    name,
    mode: st.mode & 0o7777,
    uid: 0,
    gid: 0,
    uname: 'root',
    gname: 'root',
    mtime: st.mtime,
  };
  const done = (resolveFn: () => void, rejectFn: (e: Error) => void) => (err?: Error | null) =>
    err ? rejectFn(err) : resolveFn();
  if (st.isDirectory()) {
    await new Promise<void>((res, rej) =>
      pack.entry({ ...base, type: 'directory' }, Buffer.alloc(0), done(res, rej))
    );
    for (const child of (await readdir(path)).sort()) {
      await addEntry(pack, join(path, child), `${name}/${child}`);
    }
  } else if (st.isSymbolicLink()) {
    const linkname = await readlink(path);
    await new Promise<void>((res, rej) =>
      pack.entry({ ...base, type: 'symlink', linkname }, Buffer.alloc(0), done(res, rej))
    );
  } else if (st.isFile()) {
    if (st.size === 0) {
      await new Promise<void>((res, rej) =>
        pack.entry({ ...base, type: 'file' }, Buffer.alloc(0), done(res, rej))
      );
      return;
    }
    await new Promise<void>((res, rej) => {
      const sink = pack.entry({ ...base, type: 'file', size: st.size }, done(res, rej));
      const source = createReadStream(path);
      source.on('error', rej);
      source.pipe(sink);
    });
  }
  // Sockets, FIFOs and devices have no meaning in a transfer; skip them.
}

/** Re-chunk a byte stream into pieces of at most `size` bytes. */
export async function* rechunk(
  source: AsyncIterable<Uint8Array>,
  size: number
): AsyncGenerator<Buffer> {
  let pending: Buffer[] = [];
  let length = 0;
  for await (const piece of source) {
    pending.push(Buffer.from(piece.buffer, piece.byteOffset, piece.byteLength));
    length += piece.byteLength;
    while (length >= size) {
      const joined = Buffer.concat(pending);
      yield joined.subarray(0, size);
      pending = [joined.subarray(size)];
      length -= size;
    }
  }
  if (length > 0) yield Buffer.concat(pending);
}

function safeRelative(name: string): string {
  const cleaned = posix.normalize(name.replace(/^(\.\/)+/, ''));
  if (cleaned.startsWith('/') || cleaned === '..' || cleaned.startsWith('../')) {
    throw new ZeishError(`unsafe path in archive: ${name}`);
  }
  return cleaned;
}

function inside(root: string, path: string): boolean {
  const r = resolve(root);
  const p = resolve(path);
  return p === r || p.startsWith(r + sep);
}

function writeTo(entry: Readable, file: string): Promise<void> {
  return new Promise((res, rej) => {
    const out = createWriteStream(file);
    entry.on('error', rej);
    out.on('error', rej);
    out.on('finish', res);
    entry.pipe(out);
  });
}

/**
 * Extract a remote archive: a `.`-rooted directory into `dest`, or a single file as
 * `dest`. Entries that would land outside `dest` are refused.
 */
export async function unpackTo(archivePath: string, dest: string): Promise<void> {
  const extract = tar.extract();
  const source = createReadStream(archivePath);
  source.on('error', error => extract.destroy(error));
  source.pipe(extract);
  const dirs: { path: string; mode: number }[] = [];
  let first = true;
  try {
    for await (const entry of extract) {
      const h = entry.header;
      const isRoot = h.name === '.' || h.name === './';
      if (first && isRoot && h.type === 'directory') {
        first = false;
        await mkdir(dest, { recursive: true });
        entry.resume();
        continue;
      }
      if (first && h.type === 'file') {
        await mkdir(dirname(dest), { recursive: true });
        await writeTo(entry as unknown as Readable, dest);
        await chmod(dest, (h.mode ?? 0o644) & 0o777);
        return; // single-file archive: the member is the file itself
      }
      first = false;
      const rel = safeRelative(h.name);
      const target = join(dest, rel);
      if (!inside(dest, target)) throw new ZeishError(`unsafe path in archive: ${h.name}`);
      if (h.type === 'directory') {
        await mkdir(target, { recursive: true });
        dirs.push({ path: target, mode: (h.mode ?? 0o755) & 0o777 });
        entry.resume();
      } else if (h.type === 'file' || h.type === 'contiguous-file') {
        await mkdir(dirname(target), { recursive: true });
        await writeTo(entry as unknown as Readable, target);
        await chmod(target, (h.mode ?? 0o644) & 0o777);
      } else if (h.type === 'symlink') {
        const linkname = h.linkname ?? '';
        if (!inside(dest, resolve(dirname(target), linkname))) {
          throw new ZeishError(`unsafe symlink in archive: ${h.name} -> ${linkname}`);
        }
        await mkdir(dirname(target), { recursive: true });
        await symlink(linkname, target);
        entry.resume();
      } else {
        entry.resume(); // hard links, devices, FIFOs: not extracted
      }
    }
    // Directory modes last, so read-only directories don't block their own contents.
    for (const d of dirs.reverse()) await chmod(d.path, d.mode);
  } finally {
    source.destroy();
    extract.destroy();
  }
}
