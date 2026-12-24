/**
 * TypeScript runner for the language-agnostic conformance suite (sdks/conformance).
 *
 * Maps each scenario step onto the SDK core API. Target `fake` (default) uses the
 * in-process fake backend; `region` uses ZEISH_API_KEY / ZEISH_API_URL /
 * ZEISH_CONFORMANCE_TEMPLATE against a real dev region.
 */
import { randomUUID } from 'node:crypto';
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  writeFileSync,
  chmodSync,
  statSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import { parse } from 'yaml';
import {
  AuthError,
  ExecResult,
  InvalidRequestError,
  NotFoundError,
  NotSupportedError,
  PathNotFoundError,
  SnapshotSource,
  UnavailableError,
  Zeish,
  type ExecEvent,
  type Execution,
  type Sandbox,
} from '../src/index.js';
import { FakeBackend } from './fake-backend.js';
import { MersenneTwister } from './mt.js';

type Args = Record<string, any>;
interface Scenario {
  id: string;
  needs?: string[];
  target?: string;
  steps: Record<string, any>[];
}

const SCENARIOS = join(
  dirname(fileURLToPath(import.meta.url)),
  '..',
  '..',
  '..',
  'conformance',
  'scenarios'
);
const TARGET = process.env.ZEISH_CONFORMANCE_TARGET ?? 'fake';
const ERRORS: Record<string, new (...a: any[]) => Error> = {
  not_found: NotFoundError,
  file_not_found: PathNotFoundError,
  not_supported: NotSupportedError,
  unavailable: UnavailableError,
  invalid_argument: InvalidRequestError,
  auth: AuthError,
};

const scenarios: Scenario[] = readdirSync(SCENARIOS)
  .filter(f => f.endsWith('.yaml'))
  .sort()
  .map(f => parse(readFileSync(join(SCENARIOS, f), 'utf8')) as Scenario);

function fileBytes(spec: Args): Buffer {
  if ('random_bytes' in spec) return new MersenneTwister(spec.seed).randbytes(spec.random_bytes);
  return Buffer.from(spec.content);
}

class Runner {
  vars: Record<string, string>;
  sandboxes = new Map<string, Sandbox>();
  jobs = new Map<string, Execution>();

  constructor(
    readonly client: Zeish,
    readonly fake: FakeBackend | undefined,
    template: string,
    readonly tmp: string
  ) {
    this.vars = { TEMPLATE: template };
  }

  sub<T>(value: T): T {
    if (typeof value === 'string') {
      return value.replace(/\$\{(\w+)\}/g, (_, name: string) => this.vars[name]) as T;
    }
    if (Array.isArray(value)) return value.map(v => this.sub(v)) as T;
    if (value && typeof value === 'object') {
      return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, this.sub(v)])) as T;
    }
    return value;
  }

  sb(a: Args): Sandbox {
    return this.sandboxes.get(a.sandbox ?? 'main')!;
  }

  async setup(needs: string[]): Promise<void> {
    if (!needs.includes('sandbox')) return;
    const sb = await this.client.sandboxes.create({
      template: this.vars.TEMPLATE,
      ephemeral: true,
    });
    this.sandboxes.set('main', sb);
    if (this.fake) {
      this.vars.ROOT = this.fake.root;
    } else {
      this.vars.ROOT = `/tmp/zeish-conformance-${randomUUID().slice(0, 8)}`;
      await sb.exec.run(['mkdir', '-p', this.vars.ROOT]);
    }
  }

  async step(op: string, rawArgs: unknown): Promise<unknown> {
    const a: any = this.sub(rawArgs ?? {});
    if (op.startsWith('fault.')) {
      if (!this.fake) return undefined;
      if (op === 'fault.inject') this.fake.faults.inject(a.rpc, a.code, a.times ?? 1);
      else if (op === 'fault.expire_tokens') this.fake.expireTokens();
      else if (op === 'fault.drop_stream_after_bytes')
        this.fake.dropStreamAfter = typeof a === 'number' ? a : a.bytes;
      return undefined;
    }
    switch (op) {
      case 'sandbox.create':
        return 'snapshot' in a
          ? this.client.sandboxes.create({ source: new SnapshotSource(a.snapshot) })
          : this.client.sandboxes.create({ template: a.template, ephemeral: true });
      case 'sandbox.refresh':
        return this.sb(a).refresh();
      case 'sandbox.snapshot':
        return this.sb(a).snapshot(a.name);
      case 'sandbox.clone': {
        const child = await this.sb(a).clone();
        this.sandboxes.set(a.as, child);
        return child;
      }
      case 'sandbox.destroy':
        return this.sb(a).destroy();
      case 'templates.from_image':
        return this.client.templates.fromImage(a.image);
      case 'exec.run':
        return this.sb(a).exec.run(a.argv ?? a.cmd, execOptions(a));
      case 'exec.stream': {
        const events: ExecEvent[] = [];
        for await (const ev of this.sb(a).exec.stream(a.argv ?? a.cmd, execOptions(a)))
          events.push(ev);
        return events;
      }
      case 'exec.start':
        this.jobs.set(a.as, await this.sb(a).exec.start(a.cmd));
        return undefined;
      case 'exec.send_input':
        return this.jobs.get(a.job)!.sendInput(a.data, { close: a.close ?? false });
      case 'exec.wait':
        return this.jobs.get(a.job)!.wait({ timeoutMs: 60_000 });
      case 'exec.attach': {
        const events: ExecEvent[] = [];
        for await (const ev of this.jobs.get(a.job)!.attach()) events.push(ev);
        return events;
      }
      case 'exec.signal':
        return this.jobs.get(a.job)!.signal(a.signal ?? 'term');
      case 'files.upload': {
        const local = join(this.tmp, `up-${randomUUID().slice(0, 6)}`);
        if (a.local_tree) {
          for (const [rel, content] of Object.entries<string>(a.local_tree)) {
            mkdirSync(dirname(join(local, rel)), { recursive: true });
            writeFileSync(join(local, rel), content);
          }
        } else {
          writeFileSync(local, fileBytes(a.local_file));
          if ('mode' in a.local_file)
            chmodSync(local, Number.parseInt(String(a.local_file.mode), 8));
        }
        return this.sb(a).files.upload(local, a.remote);
      }
      case 'files.download': {
        const local = join(this.tmp, `down-${randomUUID().slice(0, 6)}`);
        await this.sb(a).files.download(a.remote, local);
        return new Downloaded(local);
      }
      case 'files.write':
        return this.sb(a).files.write(a.path, a.content);
      case 'files.read':
        return this.sb(a).files.read(a.path);
      case 'files.exists':
        return this.sb(a).files.exists(a.path);
      case 'files.remove':
        return this.sb(a).files.remove(a.path, { recursive: a.recursive ?? false });
      default:
        throw new Error(`unknown operation ${op}`);
    }
  }
}

class Downloaded {
  constructor(readonly path: string) {}
}

function execOptions(a: Args) {
  return {
    ...(a.stdin !== undefined ? { stdin: a.stdin as string } : {}),
    ...(a.env ? { env: a.env as Record<string, string> } : {}),
    ...(a.cwd ? { cwd: a.cwd as string } : {}),
    ...(a.timeout_ms ? { timeoutMs: a.timeout_ms as number } : {}),
  };
}

function eventsSummary(events: ExecEvent[]) {
  const cat = (stream: string) =>
    Buffer.concat(
      events.flatMap(e => (e.kind === 'output' && e.stream === stream ? [e.data] : []))
    );
  const exits = events.filter(
    (e): e is Extract<ExecEvent, { kind: 'exited' }> => e.kind === 'exited'
  );
  expect(exits.length, `expected exactly one exited event, got ${exits.length}`).toBe(1);
  return {
    stdout: cat('stdout'),
    stderr: cat('stderr'),
    exit_code: exits[0].exitCode,
    state: exits[0].state,
    first: events[0].kind,
    last: events[events.length - 1].kind,
  } as Record<string, any>;
}

function tree(root: string): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      const full = join(dir, name);
      if (statSync(full).isDirectory()) walk(full);
      else out[relative(root, full)] = readFileSync(full, 'utf8');
    }
  };
  walk(root);
  return out;
}

function check(result: unknown, expected: Args): void {
  let view: Record<string, any> = {};
  if (
    Array.isArray(result) &&
    result.length &&
    typeof result[0] === 'object' &&
    'kind' in result[0]
  ) {
    view = eventsSummary(result as ExecEvent[]);
  } else if (result instanceof ExecResult) {
    view = {
      stdout: Buffer.from(result.stdoutBytes),
      stderr: Buffer.from(result.stderrBytes),
      exit_code: result.exitCode,
      state: result.state,
      not_ok: !result.ok,
    };
  }
  for (const [key, want] of Object.entries(expected)) {
    switch (key) {
      case 'stdout':
      case 'stderr':
        expect(view[key].toString('utf8'), key).toBe(want);
        break;
      case 'stdout_contains':
        expect(view.stdout.toString('utf8')).toContain(want);
        break;
      case 'stdout_lines':
        expect(
          view.stdout
            .toString('utf8')
            .split(/\r?\n/)
            .filter((l: string, i: number, all: string[]) => l !== '' || i < all.length - 1)
        ).toHaveLength(want);
        break;
      case 'stdout_last_line': {
        const lines = view.stdout
          .toString('utf8')
          .split(/\r?\n/)
          .filter((l: string) => l !== '');
        expect(lines[lines.length - 1]).toBe(want);
        break;
      }
      case 'state':
      case 'exit_code':
      case 'first':
      case 'last':
      case 'not_ok':
        expect(view[key], key).toBe(want);
        break;
      case 'status':
        expect((result as { status: string }).status).toBe(want);
        break;
      case 'content': {
        const data =
          result instanceof Downloaded
            ? readFileSync(result.path)
            : Buffer.from(result as Uint8Array);
        expect(data.equals(Buffer.from(want))).toBe(true);
        break;
      }
      case 'tree':
        expect(tree((result as Downloaded).path)).toEqual(want);
        break;
      case 'value':
        expect(result).toEqual(want);
        break;
      case 'random_bytes':
        expect(readFileSync((result as Downloaded).path).equals(fileBytes(expected))).toBe(true);
        break;
      case 'seed':
        break; // consumed with random_bytes
      default:
        throw new Error(`unknown assertion ${key}`);
    }
  }
}

describe('conformance', () => {
  for (const scenario of scenarios) {
    const run = (scenario.target ?? TARGET) === TARGET ? test : test.skip;
    run(scenario.id, async () => {
      let fake: FakeBackend | undefined;
      let client: Zeish;
      let template: string;
      if (TARGET === 'fake') {
        fake = new FakeBackend();
        client = new Zeish({
          apiKey: 'test-key',
          backend: fake,
          readyTimeoutMs: 10_000,
          retry: { initialBackoffMs: 10, maxBackoffMs: 50 },
        });
        template = 'tmpl-fake';
      } else {
        client = new Zeish();
        template = process.env.ZEISH_CONFORMANCE_TEMPLATE!;
      }
      const tmp = mkdtempSync(join(tmpdir(), 'zeish-conformance-'));
      const runner = new Runner(client, fake, template, tmp);
      try {
        await runner.setup(scenario.needs ?? []);
        for (const [i, step] of scenario.steps.entries()) {
          const { expect: expected = {}, ...rest } = step;
          const [[op, args]] = Object.entries(rest);
          const where = `${scenario.id} step ${i + 1} (${op})`;
          if (expected.error) {
            await expect(runner.step(op, args), where).rejects.toBeInstanceOf(
              ERRORS[expected.error]
            );
            continue;
          }
          const result = await runner.step(op, args);
          try {
            check(result, expected ?? {});
          } catch (error) {
            throw new Error(`${where}: ${(error as Error).message}`, { cause: error });
          }
        }
      } finally {
        await client.close();
        rmSync(tmp, { recursive: true, force: true });
      }
    });
  }
});
