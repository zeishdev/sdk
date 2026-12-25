import { Code, ConnectError } from '@connectrpc/connect';
import { createHash, randomBytes } from 'node:crypto';
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { open } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import {
  AuthError,
  InternetPolicy,
  InvalidRequestError,
  NotFoundError,
  NotSupportedError,
  PathNotFoundError,
  RateLimitedError,
  ReadyTimeoutError,
  SnapshotSource,
  UnavailableError,
  ZeishError,
  Zeish,
  type ExecResult,
} from '../src/index.js';
import { resolveOptions } from '../src/config.js';
import { commandSpec } from '../src/exec.js';
import { translate } from '../src/errors.js';
import { shellJoin, shellQuote } from '../src/shell.js';
import { FakeBackend, type FakeOptions } from './fake-backend.js';

let fake: FakeBackend;
let client: Zeish;

function setup(options: FakeOptions = {}, readyTimeoutMs = 10_000): void {
  fake = new FakeBackend(options);
  client = new Zeish({
    apiKey: 'test-key',
    backend: fake,
    readyTimeoutMs,
    retry: { initialBackoffMs: 5, maxBackoffMs: 20 },
  });
}

beforeEach(() => setup());
afterEach(async () => {
  await client.close();
});

describe('create', () => {
  test('makes Windows ready and refuses what needs Linux', async () => {
    const sb = await client.sandboxes.create({ template: 'windows' });
    expect(sb.info).toMatchObject({ status: 'running', guestOs: 'windows' });
    expect((await sb.exec.run('exit 3')).exitCode).toBe(3);
    await sb.files.write('a.txt', 'a');

    const ran = fake.executions.size;
    const refused = 'only available on Linux sandboxes';
    for (const call of [() => sb.exec.run('whoami', { user: 'app' })]) {
      const error = await call().catch((e: unknown) => e);
      expect(error).toBeInstanceOf(NotSupportedError);
      expect(String(error)).toContain(refused);
    }
    expect(fake.executions.size).toBe(ran);
    const term = sb.exec.terminal();
    await term.write('exit');
    for await (const _ of term);
    const [opened] = fake.cloudCalls.filter(c => c.method === 'open_terminal');
    expect(opened!.request.payload.value).toMatchObject({ argv: [], shell: '' });
  });

  test('transfers any path on Windows', async () => {
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-test-'));
    try {
      const src = join(tmp, 'src');
      const back = join(tmp, 'back');
      const files: Record<string, Buffer> = {
        'with space.txt': Buffer.from('a'),
        'grüße 日本語.txt': Buffer.from('b'),
        // More than one write.
        'sub/deeper/blob.bin': randomBytes(17 << 20),
        'sub/empty.txt': Buffer.alloc(0),
      };
      for (const [name, data] of Object.entries(files)) {
        mkdirSync(dirname(join(src, name)), { recursive: true });
        writeFileSync(join(src, name), data);
      }
      mkdirSync(join(src, 'empty folder'));

      const sb = await client.sandboxes.create({ template: 'windows' });
      await sb.files.upload(src, 'app');
      // The whole workspace, where the archive is while tar runs.
      await sb.files.download('.', back);
      expect(readdirSync(back)).toEqual(['app']);
      for (const [name, data] of Object.entries(files)) {
        expect(readFileSync(join(back, 'app', name)).equals(data)).toBe(true);
      }
      expect(existsSync(join(back, 'app/empty folder'))).toBe(true);

      for (const name of ['sub/deeper/blob.bin', 'sub/empty.txt']) {
        await sb.files.upload(join(src, name), 'one.bin');
        await sb.files.download('one.bin', join(tmp, 'new/one.bin'));
        expect(readFileSync(join(tmp, 'new/one.bin')).equals(files[name]!)).toBe(true);
      }
      await expect(sb.files.download('missing', join(tmp, 'x'))).rejects.toBeInstanceOf(
        PathNotFoundError
      );

      // Outside the workspace, into folders that do not exist yet.
      const blob = 'sub/deeper/blob.bin';
      await sb.files.upload(src, `${fake.root}/new/deep`);
      await sb.files.download(`${fake.root}/new/deep/`, join(tmp, 'far'));
      expect(readFileSync(join(tmp, 'far', blob)).equals(files[blob]!)).toBe(true);
      await sb.files.upload(join(src, 'with space.txt'), `${fake.root}/new/one file.txt`);
      await sb.files.download(`${fake.root}/new/one file.txt`, join(tmp, 'one'));
      expect(readFileSync(join(tmp, 'one'), 'utf8')).toBe('a');
      // tar on this computer has no drives, so only the command counts here.
      await sb.files.upload(src, 'C:\\zeish-no-drive\\x').catch(() => {});
      expect([...fake.executions.values()].at(-1)!.spec.env.ZEISH_ROOT).toBe('C:/');

      writeFileSync(join(src, 'bad'), 'x');
      await sb.files.write('app/bad/file', 'in the way');
      await expect(sb.files.upload(src, 'app')).rejects.toThrow('upload failed');
      await expect(sb.files.upload(src, 'one.bin')).rejects.toThrow('upload failed');
      expect((await sb.files.stat('one.bin')).type).toBe('file');
      // No archive is left behind, also after a failure.
      expect((await sb.files.list()).map(f => f.name).sort()).toEqual(['app', 'one.bin']);
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  });

  test('is retried with one idempotency key', async () => {
    fake.faults.inject('create_sandbox', 'unavailable', 2);
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    expect(sb.info.status).toBe('running');
    expect(fake.createKeys).toHaveLength(3);
    expect(new Set(fake.createKeys).size).toBe(1);
  });

  test('sends ephemeral and ttl as fields and labels', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake', ephemeral: true, ttl: 120 });
    expect(sb.info.labels).toMatchObject({
      'zeish.dev/ephemeral': 'true',
      'zeish.dev/ttl-seconds': '120',
    });
    await expect(client.sandboxes.create({ template: 't', ttl: 5 })).rejects.toThrow(TypeError);
    await expect(
      client.sandboxes.create({ template: 't', ephemeral: true, ttl: 0 })
    ).rejects.toThrow(RangeError);
  });

  test('requires exactly one of template and source', async () => {
    await expect(client.sandboxes.create({})).rejects.toThrow(TypeError);
    await expect(
      client.sandboxes.create({ template: 't', source: new SnapshotSource('s') })
    ).rejects.toThrow(TypeError);
  });

  test('from a snapshot copies its disk', async () => {
    const parent = await client.sandboxes.create({ template: 'tmpl-fake' });
    await parent.files.write('state.txt', 'parent');
    const snap = await parent.snapshot('s1');
    const child = await client.sandboxes.create({ source: new SnapshotSource(snap.id) });
    expect(await child.files.readText('state.txt')).toBe('parent');
  });

  test('create-time internet policy is refused rather than ignored', async () => {
    await expect(
      client.sandboxes.create({ template: 'tmpl-fake', internet: InternetPolicy.denyAll() })
    ).rejects.toBeInstanceOf(NotSupportedError);
  });

  test('ephemeral sandboxes are destroyed when the client closes', async () => {
    const keep = await client.sandboxes.create({ template: 'tmpl-fake' });
    const temp = await client.sandboxes.create({ template: 'tmpl-fake', ephemeral: true });
    await client.close();
    expect(fake.sandboxes.get(temp.id)?.status).not.toBe(3);
    expect(fake.sandboxes.get(keep.id)?.status).toBe(3); // RUNNING
  });

  test('createMany is one request and returns every member', async () => {
    const group = await client.sandboxes.createMany(3, { template: 'tmpl-fake' });
    expect(group).toHaveLength(3);
    expect(new Set(group.map(s => s.id)).size).toBe(3);
    expect(fake.createKeys).toHaveLength(1);
    await expect(client.sandboxes.createMany(0, { template: 't' })).rejects.toThrow(RangeError);
  });
});

describe('readiness', () => {
  test('fails fast on a terminal state', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake', wait: false });
    fake.sandboxes.get(sb.id)!.status = 9; // FAILED
    await sb.refresh();
    await expect(sb.waitReady()).rejects.toBeInstanceOf(InvalidRequestError);
  });

  test('gives the reason of a refused start', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake', wait: false });
    const record = fake.sandboxes.get(sb.id)!;
    record.status = 8; // STOPPED
    record.lastError = 'insufficient memory';
    await sb.refresh();
    await expect(sb.waitReady()).rejects.toThrow('stopped: insufficient memory');
  });

  test('times out and removes the sandbox', async () => {
    await client.close();
    setup({ readyAfter: 1_000_000 }, 400);
    await expect(client.sandboxes.create({ template: 'tmpl-fake' })).rejects.toBeInstanceOf(
      ReadyTimeoutError
    );
    const [sb] = [...fake.sandboxes.values()];
    expect(sb.status).toBe(11); // DESTROYED
  });

  test('probes steadily with one grant until the sandbox answers', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake', wait: false });
    await sb.refresh();
    const getAccess = vi.spyOn(fake.control, 'getSandboxAccess');
    const probes: number[] = [];
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    vi.spyOn((sb as any).access, 'unary').mockImplementation(async () => {
      probes.push(performance.now());
      // A proxy closes the connection while the access grant is on its way.
      if (probes.length === 1) throw new ZeishError('');
      if (probes.length < 6) throw new UnavailableError('no route yet');
    });
    await sb.waitReady();
    // One that an older server answers at once, and one for the probes.
    expect(getAccess).toHaveBeenCalledTimes(2);
    // A wait that doubled would reach 3.2 s here.
    const waits = probes.slice(1).map((at, i) => at - probes[i]);
    expect(Math.max(...waits)).toBeLessThan(1000);
  });

  test('uses the answer of a server that waits for the start', async () => {
    fake.waitsForStart = true;
    fake.readyAfter = 1_000_000;
    const getAccess = vi.spyOn(fake.control, 'getSandboxAccess');
    const getSandbox = vi.spyOn(fake.control, 'getSandbox');
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    expect(sb.info.status).toBe('running');
    expect(getSandbox).not.toHaveBeenCalled();
    // No command of ours runs before the user's first one.
    expect(fake.executions.size).toBe(0);
    expect((await sb.exec.run('echo hi')).stdout).toBe('hi\n');
    expect(getAccess).toHaveBeenCalledTimes(1);
  });

  test('destroy is idempotent', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    await sb.destroy();
    await sb.destroy();
  });
});

describe('data plane', () => {
  test('sends stdin through SendInput', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const r = await sb.exec.run('cat', { stdin: 'via stdin' });
    expect(r.stdout).toBe('via stdin');
    expect(r.ok).toBe(true);
  });

  test.each([false, true])('a slow reader gets all input (aborted: %s)', async aborts => {
    fake.abortsShortWrites = aborts;
    const data = randomBytes(3 << 20);
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const r = await sb.exec.run('sleep 0.3; shasum -a 256 || sha256sum', { stdin: data });
    expect(r.stdout.split(' ')[0]).toBe(createHash('sha256').update(data).digest('hex'));

    const job = await sb.exec.start('sleep 0.3; wc -c');
    // Two calls at once must not mix.
    const totals = await Promise.all([
      job.sendInput(data),
      job.sendInput('x'.repeat(100_000), { close: true }),
    ]);
    expect(totals).toEqual([data.length, data.length + 100_000]);
    expect(Number((await job.wait()).stdout)).toBe(data.length + 100_000);
  });

  test.each([false, true])(
    'a command may end without reading all input (during a send: %s)',
    async endsDuringSend => {
      fake.endsDuringSend = endsDuringSend;
      const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
      const first = await sb.exec.run('head -1', { stdin: 'line\n'.repeat(400_000) });
      expect([first.exitCode, first.stdout]).toEqual([0, 'line\n']);
      const none = await sb.exec.run('echo done; exit 3', { stdin: 'x'.repeat(2_000_000) });
      expect([none.exitCode, none.stdout]).toEqual([3, 'done\n']);
    }
  );

  test.each(['usable', 'full', 'hidden'])('an upload is complete (workspace: %s)', async state => {
    if (state === 'full') fake.writeCap = 1_000_000;
    fake.hidesWrites = state === 'hidden';
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-test-'));
    try {
      writeFileSync(join(tmp, 'big'), randomBytes(2_000_000));
      const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
      await sb.files.upload(tmp, `${fake.root}/up`);
      const up = readFileSync(join(fake.root, 'up/big'));
      expect(up.equals(readFileSync(join(tmp, 'big')))).toBe(true);
      expect(await sb.files.list()).toEqual([]);
      await expect(sb.files.upload(tmp, '/dev/null/x')).rejects.toThrow(/upload failed .*/);
      // Sent through stdin only when the archive did not arrive.
      expect(fake.faults.calls.get('exec.start') ?? 0).toBe(state === 'usable' ? 0 : 2);
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  });

  test('input fails when nothing reads it', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const job = await sb.exec.start('sleep 30');
    const now = Date.now();
    // Every look at the clock is 100 seconds after the last one.
    let looks = 0;
    const clock = vi.spyOn(Date, 'now').mockImplementation(() => now + 100_000 * looks++);
    try {
      await expect(job.sendInput(Buffer.alloc(3 << 20))).rejects.toThrow(
        /stopped reading .* of 3145728 bytes/
      );
    } finally {
      clock.mockRestore();
    }
    await job.kill();
  });

  test('uploads many small files completely', async () => {
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-test-'));
    try {
      const names = Array.from({ length: 400 }, (_, n) => `${String(n).padStart(4, '0')}.txt`);
      mkdirSync(join(tmp, 'src'));
      for (const name of names) writeFileSync(join(tmp, 'src', name), name.repeat(200));
      const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
      await sb.files.upload(join(tmp, 'src'), `${fake.root}/many`);
      await sb.files.download(`${fake.root}/many`, join(tmp, 'back'));
      expect(readdirSync(join(tmp, 'back')).sort()).toEqual(names);
      for (const name of names) {
        expect(readFileSync(join(tmp, 'back', name), 'utf8')).toBe(name.repeat(200));
      }
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  });

  test('a failed upload says why', async () => {
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-test-'));
    try {
      writeFileSync(join(tmp, 'big'), randomBytes(3 << 20));
      const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
      await expect(sb.files.upload(tmp, '/dev/null/x')).rejects.toThrow(
        /upload failed [^]*(\/dev\/null|Not a directory)/
      );
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  });

  test('check() raises ExecError with the output tail', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const r = await sb.exec.run('echo oops >&2; exit 4');
    expect(() => r.check()).toThrow(/exit 4.*oops/s);
  });

  test('attach replays only unseen bytes', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const job = await sb.exec.start('printf abcdef');
    await job.wait();
    let out = '';
    for await (const ev of job.attach(3))
      if (ev.kind === 'output' && ev.stream === 'stdout') out += Buffer.from(ev.data).toString();
    expect(out).toBe('def');
  });

  test('a rotated token is refreshed once, a persistent rejection is an AuthError', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    fake.expireTokens();
    expect((await sb.exec.run('echo ok')).stdout).toBe('ok\n');
    fake.faults.inject('exec.run', 'unauthenticated', 2);
    await expect(sb.exec.run('echo no')).rejects.toBeInstanceOf(AuthError);
  });

  test('workspace API: list, stat, mkdir', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    await sb.files.mkdir('a/b');
    await sb.files.write('a/b/c.txt', 'x', { mode: 0o600 });
    expect((await sb.files.list('a', { recursive: true })).map(f => f.path)).toEqual([
      'a/b',
      'a/b/c.txt',
    ]);
    expect((await sb.files.stat('a/b/c.txt')).size).toBe(1);
    await expect(sb.files.stat('nope')).rejects.toBeInstanceOf(NotFoundError);
  });

  test('sandbox-scoped internet policy is sent as policy JSON', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    await sb.setInternetPolicy(InternetPolicy.allowOnly(['pypi.org']));
    expect(JSON.parse(fake.policyRules.get(sb.id)!)).toEqual({
      mode: 'allow-list',
      destinations: ['pypi.org'],
    });
    await sb.setInternetPolicy(null);
    expect(fake.policyRules.get(sb.id)).toBe('null');
  });

  test('downloads save everything when a write takes only a part', async () => {
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-test-'));
    const handle = await open(tmp);
    const proto = Object.getPrototypeOf(handle);
    await handle.close();
    const write = proto.write;
    const spy = vi.spyOn(proto, 'write').mockImplementation(function (this: unknown, ...args) {
      const data = args[0] as Uint8Array;
      return write.call(this, data.subarray(0, Math.ceil(data.length / 2)));
    });
    try {
      const src = join(tmp, 'src');
      const back = join(tmp, 'back');
      writeFileSync(src, randomBytes(3_000_000));
      const paths = { windows: 'one.bin', t: `${fake.root}/one.bin` };
      for (const [template, remote] of Object.entries(paths)) {
        const sb = await client.sandboxes.create({ template });
        await sb.files.upload(src, remote);
        await sb.files.download(remote, back);
        expect(readFileSync(back).equals(readFileSync(src))).toBe(true);
      }
    } finally {
      spy.mockRestore();
      rmSync(tmp, { recursive: true });
    }
  });

  test('downloads refuse symlinks that point outside the destination', async () => {
    const sb = await client.sandboxes.create({ template: 'tmpl-fake' });
    const tmp = mkdtempSync(join(tmpdir(), 'zeish-escape-'));
    try {
      // A hostile archive: member name climbs out of the destination.
      await sb.exec.run(
        `mkdir -p ${fake.root}/evil && cd ${fake.root}/evil && ln -s /etc/passwd link`
      );
      await expect(sb.files.download(`${fake.root}/evil`, join(tmp, 'out'))).rejects.toBeInstanceOf(
        ZeishError
      );
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  });
});

describe('units', () => {
  test('shell quoting matches shlex', () => {
    expect(shellQuote('abc-1.2/x')).toBe('abc-1.2/x');
    expect(shellQuote('')).toBe("''");
    expect(shellQuote('a b')).toBe("'a b'");
    expect(shellQuote("it's")).toBe(`'it'"'"'s'`);
    expect(shellJoin(['echo', 'a b', '$x'])).toBe("echo 'a b' '$x'");
  });

  test('command spec wraps non-root users', () => {
    expect(commandSpec('id', { user: 'root' }).shell).toBe('id');
    expect(commandSpec('id', { user: 0 }).shell).toBe('id');
    expect(commandSpec('id', { user: 'app' }).shell).toBe('su -s /bin/sh app -c id');
    expect(commandSpec(['echo', 'a b'], { user: 1000 }).shell).toBe(
      "setpriv --reuid=1000 --regid=1000 --clear-groups /bin/sh -c 'echo '\"'\"'a b'\"'\"''"
    );
    const argv = commandSpec(['ls', '-l'], { cwd: '/tmp', env: { A: '1' }, timeoutMs: 1500 });
    expect(argv.argv).toEqual(['ls', '-l']);
    expect(argv.shell).toBe('');
    expect([argv.workingDir, argv.timeoutMs, argv.env.A]).toEqual(['/tmp', 1500, '1']);
  });

  test('wire errors map to the SDK hierarchy', () => {
    const cases: [Code, new (...a: any[]) => Error, string][] = [
      [Code.Unauthenticated, AuthError, 'unauthenticated'],
      [Code.PermissionDenied, AuthError, 'permission_denied'],
      [Code.NotFound, NotFoundError, 'not_found'],
      [Code.FailedPrecondition, InvalidRequestError, 'failed_precondition'],
      [Code.ResourceExhausted, RateLimitedError, 'resource_exhausted'],
      [Code.DeadlineExceeded, UnavailableError, 'deadline_exceeded'],
      [Code.Unimplemented, NotSupportedError, 'unimplemented'],
    ];
    for (const [code, cls, name] of cases) {
      const err = translate(new ConnectError('boom', code), 'ctx');
      expect(err).toBeInstanceOf(cls);
      expect(err.message).toBe('ctx: boom');
      expect(err.code).toBe(name);
    }
    expect(translate(new Error('socket hang up'))).toBeInstanceOf(ZeishError);
  });

  test('credentials: explicit bearer beats ambient key; missing is a clear error', () => {
    const home = mkdtempSync(join(tmpdir(), 'zeish-home-'));
    const prior = process.env.HOME;
    process.env.HOME = home;
    try {
      const o = resolveOptions({ bearerToken: 'tok' }, { ZEISH_API_KEY: 'ambient' });
      expect([o.apiKey, o.bearerToken]).toEqual([undefined, 'tok']);
      expect(resolveOptions({}, { ZEISH_API_KEY: 'k', ZEISH_API_URL: 'http://x/' }).apiUrl).toBe(
        'http://x'
      );
      expect(() => resolveOptions({}, {})).toThrow(/No Zeish credentials/);
      expect(() => resolveOptions({ apiKey: 'a', bearerToken: 'b' }, {})).toThrow(/not both/);
    } finally {
      process.env.HOME = prior;
      rmSync(home, { recursive: true, force: true });
    }
  });

  test('templates.fromImage is not supported yet', async () => {
    await expect(client.templates.fromImage('python:3.12')).rejects.toBeInstanceOf(
      NotSupportedError
    );
    expect((await client.templates.list()).map(t => t.id)).toEqual(['tmpl-fake']);
  });

  test('access and observability methods', async () => {
    const sb = await client.sandboxes.create({ template: 't' });
    expect(await sb.terminalUrl()).toMatch(/^https:\/\/term\.fake\//);
    const preview = await sb.previewCode(3000, { path: '/x' });
    expect(preview.url.endsWith('.fake/x') && preview.code === 'code-1').toBe(true);
    await sb.sharePort(3000, 'public');
    expect((await sb.logs({ service: 'app' })).map(e => e.message)).toEqual(['up']);
    expect((await sb.events()).map(e => e.type)).toEqual(['state']);
    expect((await sb.kill()).id).toBe(sb.id);
  });
});
