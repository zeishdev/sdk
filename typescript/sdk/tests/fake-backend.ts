/**
 * In-process fake of the Zeish control plane and sandboxd, for the conformance suite.
 *
 * It implements the generated client method shapes (`fn(request, { headers, timeoutMs })`)
 * and runs commands with the local `/bin/sh`, so exec semantics and tar transfers are
 * exercised for real. Scenarios use `${ROOT}` (a temp dir here, a scratch dir in a real
 * sandbox) for absolute paths. Faults are injected per RPC name.
 */
import { create, fromJson, type JsonValue, type Message } from '@bufbuild/protobuf';
import { ValueSchema } from '@bufbuild/protobuf/wkt';
import { Code, ConnectError } from '@connectrpc/connect';
import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import {
  cpSync,
  existsSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  realpathSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { constants as osConstants, tmpdir } from 'node:os';
import { join, relative, resolve, sep } from 'node:path';
import { FilesResponseSchema } from '../src/gen/zeish/cloud/control/v1/files_pb.js';
import * as desktopPb from '../src/gen/zeish/desktop/v1/desktop_pb.js';
import { WatchEventsResponseSchema } from '../src/gen/zeish/events/v1/events_pb.js';
import { AuditResponseSchema } from '../src/gen/zeish/cloud/control/v1/audit_pb.js';
import { AuthResponseSchema } from '../src/gen/zeish/cloud/control/v1/auth_pb.js';
import { BillingResponseSchema } from '../src/gen/zeish/cloud/control/v1/billing_pb.js';
import { UpdateOrganizationLimitsResponseSchema } from '../src/gen/zeish/cloud/control/v1/limits_pb.js';
import { OrganizationsResponseSchema } from '../src/gen/zeish/cloud/control/v1/organizations_pb.js';
import { UsageResponseSchema } from '../src/gen/zeish/cloud/control/v1/usage_pb.js';
import { FETCH_WINDOWS, UNPACK_WINDOWS } from '../src/files.js';
import { SupportResponseSchema } from '../src/gen/zeish/cloud/control/v1/support_pb.js';
import { UsersResponseSchema } from '../src/gen/zeish/cloud/control/v1/users_pb.js';
import { ProgrammaticAccessResponseSchema } from '../src/gen/zeish/cloud/control/v1/programmatic_access_pb.js';
import { CreateNetworkResponseSchema } from '../src/gen/zeish/cloud/control/v1/resources_pb.js';
import { SecretsResponseSchema } from '../src/gen/zeish/cloud/control/v1/secrets_pb.js';
import { SshKeysResponseSchema } from '../src/gen/zeish/cloud/control/v1/ssh_keys_pb.js';
import {
  InternetPolicyResponseSchema,
  type InternetPolicyRequest,
} from '../src/gen/zeish/cloud/control/v1/internet_policy_pb.js';
import {
  CreateTemplateResponseSchema,
  GetTemplateResponseSchema,
  ListTemplatesResponseSchema,
  TemplateSchema,
} from '../src/gen/zeish/cloud/control/v1/templates_pb.js';
import {
  UpdateSandboxResponseSchema,
  CloneSandboxResponseSchema,
  CreatePreviewCodeResponseSchema,
  GetTerminalUrlResponseSchema,
  KillSandboxResponseSchema,
  ListEventsResponseSchema,
  ListLogsResponseSchema,
  SharePortResponseSchema,
  CreateSandboxResponseSchema,
  CreateSnapshotResponseSchema,
  DeleteSandboxResponseSchema,
  DeleteSnapshotResponseSchema,
  CreateDesktopAccessResponseSchema,
  GetSandboxAccessResponseSchema,
  GetSandboxResponseSchema,
  ListSandboxesResponseSchema,
  ListSnapshotsResponseSchema,
  SandboxSchema,
  SandboxState,
  SnapshotSchema,
  type CreateSandboxRequest,
  type CreateSandboxResponse,
  type Sandbox,
  type Snapshot,
} from '../src/gen/zeish/sandbox/control/v1/control_pb.js';
import {
  FileMetadataSchema,
  FileType,
  ListDirectoryResponseSchema,
  MakeDirectoryResponseSchema,
  ReadFileStreamResponseSchema,
  RemovePathResponseSchema,
  StatPathResponseSchema,
  WriteFileStreamResponseSchema,
  type WriteFileStreamRequest,
} from '../src/gen/zeish/sandbox/data/v1/data_pb.js';
import {
  AttachResponseSchema,
  ExecEventSchema,
  ExecutionSchema,
  ExecutionState,
  GetResponseSchema,
  ListResponseSchema,
  OpenTerminalResponseSchema,
  OutputStream,
  RunExitedSchema,
  RunResponseSchema,
  SendInputResponseSchema,
  Signal,
  SignalResponseSchema,
  StartResponseSchema,
  WaitResponseSchema,
  type CommandSpec,
  type ExecEvent,
} from '../src/gen/zeish/sandbox/exec/v1/exec_pb.js';
import type {
  AccessApi,
  AuditApi,
  AuthApi,
  Backend,
  BillingApi,
  LimitsApi,
  OrganizationsApi,
  UsageApi,
  SupportApi,
  UsersApi,
  ControlApi,
  FilesApi,
  DataPlane,
  PoliciesApi,
  ResourcesApi,
  SecretsApi,
  SshKeysApi,
  TemplatesApi,
} from '../src/transport.js';

interface Opts {
  headers?: Record<string, string>;
  timeoutMs?: number;
}

const RUNNING = SandboxState.RUNNING;

const now = (offsetSeconds = 0) => new Date(Date.now() + offsetSeconds * 1000).toISOString();
const pascal = (name: string) => name.replace(/(^|_)(\w)/g, (_, __, c: string) => c.toUpperCase());

export class Faults {
  private pending = new Map<string, Code[]>();
  calls = new Map<string, number>();

  inject(rpc: string, code: string, times = 1): void {
    const list = this.pending.get(rpc) ?? [];
    for (let i = 0; i < times; i++) list.push(Code[pascal(code) as keyof typeof Code] as Code);
    this.pending.set(rpc, list);
  }

  check(rpc: string): void {
    this.calls.set(rpc, (this.calls.get(rpc) ?? 0) + 1);
    const code = this.pending.get(rpc)?.shift();
    if (code !== undefined) throw new ConnectError(`injected ${Code[code]} on ${rpc}`, code);
  }
}

// bsdtar where there is one, since Windows has that. On macOS it would add `._` files
// without COPYFILE_DISABLE.
const WINDOWS_TAR = existsSync('/usr/bin/bsdtar') ? '/usr/bin/bsdtar' : 'tar';
// What the two cmd.exe lines of the SDK do.
const FETCH_IN_SH = String.raw`P=$(printf %s "$ZEISH_PATH" | tr '\\' /); W=$PWD
if [ -d "$P" ]; then
  cd "$P" && ${WINDOWS_TAR} --format=pax "--exclude=$ZEISH_COPY" -cf "$W/$ZEISH_COPY" .
elif [ -e "$P" ]; then cp "$P" "$ZEISH_COPY" && exit 43
else exit 44; fi`;
const UNPACK_IN_SH = String.raw`D=$(printf %s "$ZEISH_DIR" | tr '\\' /)
case $D in ?:*) echo "no drives here" >&2; exit 1;; esac
mkdir -p "$D" && ${WINDOWS_TAR} -xPf "$ZEISH_COPY" -C "$ZEISH_ROOT"`;

// -- control plane ------------------------------------------------------------------------

class FakeControl {
  constructor(private b: FakeBackend) {}

  private auth(rpc: string, o?: Opts): void {
    this.b.faults.check(rpc);
    if (o?.headers?.['x-api-key'] !== this.b.apiKey)
      throw new ConnectError('bad api key', Code.Unauthenticated);
  }

  private get(id: string): Sandbox {
    const sb = this.b.sandboxes.get(id);
    if (!sb || sb.status === SandboxState.DESTROYED) {
      throw new ConnectError(`sandbox ${id} not found`, Code.NotFound);
    }
    return sb;
  }

  async createSandbox(req: CreateSandboxRequest, o?: Opts) {
    const key = o?.headers?.['Idempotency-Key'];
    if (key) this.b.createKeys.push(key);
    this.auth('create_sandbox', o);
    if (key && this.b.replies.has(key)) return this.b.replies.get(key)!;
    const snapshotId = req.source?.kind.case === 'snapshotId' ? req.source.kind.value : '';
    if (!req.name || !(req.templateId || snapshotId)) {
      throw new ConnectError('name and template_id are required', Code.InvalidArgument);
    }
    // Same rules as apps/api sandbox provisioning.
    if (req.ephemeral !== (req.ttlSeconds >= 1 && req.ttlSeconds <= 86400)) {
      throw new ConnectError('ttl_seconds goes with ephemeral', Code.InvalidArgument);
    }
    let source: Snapshot | undefined;
    if (snapshotId) {
      source = [...this.b.snapshots.values()].flat().find(s => s.id === snapshotId);
      if (!source) throw new ConnectError(`snapshot ${snapshotId} not found`, Code.NotFound);
    }
    const count = req.count ?? 1;
    const made: Sandbox[] = [];
    for (let i = 0; i < count; i++) {
      const sb = this.b.newSandbox(count > 1 ? `${req.name}-${i}` : req.name, req.templateId, {
        ...req.labels,
      });
      if (source)
        cpSync(this.b.workspace(source.sandboxId), this.b.workspace(sb.id), { recursive: true });
      made.push(sb);
    }
    const response: CreateSandboxResponse = create(CreateSandboxResponseSchema, {
      sandbox: made[0],
      sandboxes: made,
    });
    if (key) this.b.replies.set(key, response);
    return response;
  }

  async getSandbox(req: { id: string }, o?: Opts) {
    this.auth('get_sandbox', o);
    const sb = this.get(req.id);
    this.b.advance(sb);
    return create(GetSandboxResponseSchema, { sandbox: sb });
  }

  async listSandboxes(_req: unknown, o?: Opts) {
    this.auth('list_sandboxes', o);
    const live = [...this.b.sandboxes.values()].filter(s => s.status !== SandboxState.DESTROYED);
    return create(ListSandboxesResponseSchema, { sandboxes: live });
  }

  async deleteSandbox(req: { id: string }, o?: Opts) {
    this.auth('delete_sandbox', o);
    const sb = this.get(req.id);
    sb.status = SandboxState.DESTROYED;
    return create(DeleteSandboxResponseSchema, { sandbox: sb });
  }

  async cloneSandbox(req: { id: string; name: string }, o?: Opts) {
    this.auth('clone_sandbox', o);
    const src = this.get(req.id);
    const sb = this.b.newSandbox(req.name, src.templateId, { ...src.labels });
    // A clone carries the source's disk: copy its workspace.
    cpSync(this.b.workspace(src.id), this.b.workspace(sb.id), { recursive: true });
    return create(CloneSandboxResponseSchema, { sandbox: sb });
  }

  async getSandboxAccess(req: { id: string; waitSeconds: number }, o?: Opts) {
    this.auth('get_sandbox_access', o);
    const sb = this.get(req.id);
    const waited = this.b.waitsForStart && req.waitSeconds > 0;
    if (waited) sb.status = RUNNING;
    if (sb.status !== RUNNING)
      throw new ConnectError('Sandbox has no live runtime', Code.InvalidArgument);
    const token = `tok-${randomUUID().slice(0, 8)}`;
    this.b.tokens.set(sb.id, token);
    return create(GetSandboxAccessResponseSchema, {
      sandboxRpcUrl: `fake://${sb.id}`,
      token,
      expiresAt: now(this.b.tokenTtl),
      sandbox: waited ? sb : undefined,
    });
  }

  async createDesktopAccess(req: { id: string; display: string }, o?: Opts) {
    this.auth('create_desktop_access', o);
    this.b.cloudCalls.push({ method: 'create_desktop_access', request: req });
    const scripted = this.b.cloudReplies.get('create_desktop_access');
    if (scripted) return scripted;
    // The desktop surface has its own credential, separate from the sandbox grant.
    const sb = this.get(req.id);
    const token = `desk-${randomUUID().slice(0, 8)}`;
    this.b.desktopTokens.set(sb.id, token);
    return create(CreateDesktopAccessResponseSchema, {
      token,
      expiresAt: now(this.b.tokenTtl),
      desktopRpcUrl: `fake://${sb.id}`,
      display: req.display || 'd1',
    });
  }

  async createSnapshot(req: { id: string; displayName: string }, o?: Opts) {
    this.auth('create_snapshot', o);
    this.get(req.id);
    const snap = create(SnapshotSchema, {
      id: `snap-${randomUUID().slice(0, 8)}`,
      sandboxId: req.id,
      displayName: req.displayName,
      status: 'pending',
      createdAt: now(),
    });
    this.b.snapshotsOf(req.id).push(snap);
    return create(CreateSnapshotResponseSchema, { snapshot: snap });
  }

  async listSnapshots(req: { id: string }, o?: Opts) {
    this.auth('list_snapshots', o);
    const list = this.b.snapshotsOf(req.id);
    for (const s of list) s.status = 'ready'; // ready on the next look
    return create(ListSnapshotsResponseSchema, { snapshots: list });
  }

  async deleteSnapshot(req: { id: string; snapshotId: string }, o?: Opts) {
    this.auth('delete_snapshot', o);
    this.b.snapshots.set(
      req.id,
      this.b.snapshotsOf(req.id).filter(s => s.id !== req.snapshotId)
    );
    return create(DeleteSnapshotResponseSchema, {});
  }

  async killSandbox(req: { id: string }, o?: Opts) {
    this.auth('kill_sandbox', o);
    const sb = this.get(req.id);
    sb.status = SandboxState.STOPPED;
    return create(KillSandboxResponseSchema, { sandbox: sb });
  }

  async getTerminalUrl(req: { id: string }, o?: Opts) {
    this.auth('get_terminal_url', o);
    return create(GetTerminalUrlResponseSchema, {
      url: `https://term.fake/${this.get(req.id).id}`,
    });
  }

  async createPreviewCode(req: { id: string; port: number; path: string }, o?: Opts) {
    this.auth('create_preview_code', o);
    const sb = this.get(req.id);
    return create(CreatePreviewCodeResponseSchema, {
      url: `https://${req.port}-${sb.id}.fake${req.path}`,
      code: 'code-1',
      expiresAt: now(60),
    });
  }

  async sharePort(req: { id: string }, o?: Opts) {
    this.auth('share_port', o);
    return create(SharePortResponseSchema, { sandbox: this.get(req.id) });
  }

  async listLogs(req: { id: string; service: string }, o?: Opts) {
    this.auth('list_logs', o);
    this.get(req.id);
    return create(ListLogsResponseSchema, {
      entries: [{ timestamp: now(), service: req.service || 'boot', message: 'up' }],
    });
  }

  async listEvents(req: { id: string }, o?: Opts) {
    this.auth('list_events', o);
    this.get(req.id);
    return create(ListEventsResponseSchema, { events: [{ id: 'e1', type: 'state' }] });
  }
}

class FakeTemplates {
  constructor(private b: FakeBackend) {}
  async getTemplate(req: { id: string }) {
    this.b.faults.check('get_template');
    return create(GetTemplateResponseSchema, {
      template: create(TemplateSchema, { id: req.id, name: req.id }),
    });
  }
  async listTemplates() {
    return create(ListTemplatesResponseSchema, {
      templates: [create(TemplateSchema, { id: 'tmpl-fake', name: 'fake' })],
    });
  }
}

class FakePolicies {
  constructor(private b: FakeBackend) {}
  async updateSandboxPolicy(req: InternetPolicyRequest) {
    this.b.faults.check('update_sandbox_policy');
    this.b.policyRules.set(req.sandboxId, req.json);
    return create(InternetPolicyResponseSchema, {});
  }
}

// -- sandboxd --------------------------------------------------------------------------------

class FakeExecution {
  out: Record<number, Buffer> = {
    [OutputStream.STDOUT]: Buffer.alloc(0),
    [OutputStream.STDERR]: Buffer.alloc(0),
  };
  state = ExecutionState.RUNNING;
  exitCode = 0;
  signal = 0;
  startedMs = Date.now();
  endedMs = 0;
  proc?: ChildProcessWithoutNullStreams;
  stdinBytes = 0;
  private waiters: (() => void)[] = [];

  constructor(
    readonly id: string,
    readonly spec: CommandSpec
  ) {}

  notify(): void {
    const w = this.waiters;
    this.waiters = [];
    for (const f of w) f();
  }
  changed(): Promise<void> {
    return new Promise(r => this.waiters.push(r));
  }
  append(which: number, chunk: Buffer): void {
    this.out[which] = Buffer.concat([this.out[which], chunk]);
    this.notify();
  }
  finish(state: ExecutionState): void {
    this.state = state;
    this.endedMs = Date.now();
    this.notify();
  }

  proto() {
    return create(ExecutionSchema, {
      executionId: this.id,
      state: this.state,
      exitCode: this.exitCode,
      termSignal: this.signal,
      startedAtUnixMs: BigInt(this.startedMs),
      endedAtUnixMs: BigInt(this.endedMs),
      spec: this.spec,
      stdoutTail: this.out[OutputStream.STDOUT].subarray(-4096),
      stderrTail: this.out[OutputStream.STDERR].subarray(-4096),
      stdoutBytes: BigInt(this.out[OutputStream.STDOUT].length),
      stderrBytes: BigInt(this.out[OutputStream.STDERR].length),
    });
  }

  exitedEvent(truncated: boolean) {
    return create(ExecEventSchema, {
      event: {
        case: 'exited',
        value: {
          state: this.state,
          exitCode: this.exitCode,
          termSignal: this.signal,
          endedAtUnixMs: BigInt(this.endedMs),
          outputTruncated: truncated,
        },
      },
    });
  }
}

/** DesktopService: records each request and answers from `cloudReplies` (empty when unscripted). */
function fakeDesktop(b: FakeBackend, sid: string) {
  return new Proxy(
    {},
    {
      get: (_target, name: string) => async (req: unknown, o?: Opts) => {
        const method = name.replace(/[A-Z]/g, c => `_${c.toLowerCase()}`);
        b.faults.check(`desktop.${method}`);
        if (o?.headers?.authorization !== `Bearer ${b.desktopTokens.get(sid)}`) {
          throw new ConnectError('desktop token rejected', Code.Unauthenticated);
        }
        const owner = b.displayOwners.get((req as { display?: string }).display ?? '');
        if (owner !== undefined && o?.headers?.['x-zeish-window-owner'] !== owner) {
          throw new ConnectError('display is owned by another session', Code.PermissionDenied);
        }
        b.cloudCalls.push({ method, request: req });
        const reply = b.cloudReplies.get(method);
        if (reply) return reply;
        const schema = (desktopPb as Record<string, unknown>)[
          `${name[0].toUpperCase()}${name.slice(1)}ResponseSchema`
        ];
        return create(schema as never);
      },
    }
  );
}

class FakeEvents {
  constructor(
    private b: FakeBackend,
    private sid: string
  ) {}

  /** Streams the events scripted in `cloudReplies.get('watch_events')`. */
  async *watchEvents(req: unknown, o?: Opts) {
    this.b.faults.check('events.watch_events');
    if (o?.headers?.authorization !== `Bearer ${this.b.tokens.get(this.sid)}`) {
      throw new ConnectError('data-plane token rejected', Code.Unauthenticated);
    }
    this.b.cloudCalls.push({ method: 'watch_events', request: req });
    for (const event of (this.b.cloudReplies.get('watch_events') as unknown[]) ?? []) {
      yield create(WatchEventsResponseSchema, { event: event as never });
    }
  }
}

class FakeExec {
  constructor(
    private b: FakeBackend,
    private sid: string
  ) {}

  /** A scripted PTY: echoes stdin back upper-cased and exits 7 on `exit`. */
  async *openTerminal(requests: AsyncIterable<unknown>, o?: Opts) {
    this.auth('open_terminal', o);
    for await (const req of requests) {
      this.b.cloudCalls.push({ method: 'open_terminal', request: req });
      const { payload } = req as { payload: { case?: string; value?: Uint8Array } };
      if (payload.case !== 'stdin') continue;
      if (Buffer.from(payload.value!).toString().trim() === 'exit') {
        yield create(OpenTerminalResponseSchema, {
          payload: { case: 'exited', value: create(RunExitedSchema, { exitCode: 7 }) },
        });
        return;
      }
      yield create(OpenTerminalResponseSchema, {
        payload: {
          case: 'data',
          value: new TextEncoder().encode(Buffer.from(payload.value!).toString().toUpperCase()),
        },
      });
    }
  }

  auth(rpc: string, o?: Opts): void {
    this.b.faults.check(`exec.${rpc}`);
    if (o?.headers?.authorization !== `Bearer ${this.b.tokens.get(this.sid)}`) {
      throw new ConnectError('data-plane token rejected', Code.Unauthenticated);
    }
  }

  private spawnExecution(spec: CommandSpec, keepStdin: boolean): FakeExecution {
    const x = new FakeExecution(randomUUID().replace(/-/g, '').slice(0, 12), spec);
    this.b.executions.set(x.id, x);
    const argv = spec.shell ? ['/bin/sh', '-c', spec.shell] : [...spec.argv];
    if (this.b.sandboxes.get(this.sid)?.guestOs === 'windows') {
      if (spec.shell === FETCH_WINDOWS) argv[2] = FETCH_IN_SH;
      else if (spec.shell === UNPACK_WINDOWS) argv[2] = UNPACK_IN_SH;
      // Linux programs do not exist there.
      else if (!spec.shell) argv[0] = `missing-${argv[0]}`;
    }
    let cwd = this.b.workspace(this.sid);
    if (spec.workingDir)
      cwd = spec.workingDir.startsWith('/') ? spec.workingDir : join(cwd, spec.workingDir);
    const proc = spawn(argv[0], argv.slice(1), {
      cwd,
      env: { ...process.env, COPYFILE_DISABLE: '1', ...spec.env },
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    x.proc = proc;
    let timedOut = false;
    let timer: NodeJS.Timeout | undefined;
    if (spec.timeoutMs) {
      timer = setTimeout(() => {
        timedOut = true;
        proc.kill('SIGKILL');
      }, spec.timeoutMs);
    }
    proc.stdin.on('error', () => undefined);
    proc.stdout.on('data', (c: Buffer) => x.append(OutputStream.STDOUT, c));
    proc.stderr.on('data', (c: Buffer) => x.append(OutputStream.STDERR, c));
    proc.on('error', err => {
      clearTimeout(timer);
      x.exitCode = 127;
      x.out[OutputStream.STDERR] = Buffer.from(String(err));
      x.finish(ExecutionState.FAILED_TO_START);
    });
    proc.on('close', (code, signal) => {
      clearTimeout(timer);
      if (x.state !== ExecutionState.RUNNING) return;
      if (timedOut) {
        x.finish(ExecutionState.TIMED_OUT);
      } else if (signal) {
        x.signal = osConstants.signals[signal] ?? 0;
        x.finish(ExecutionState.SIGNALED);
      } else {
        x.exitCode = code ?? 0;
        x.finish(ExecutionState.EXITED);
      }
    });
    if (!keepStdin) proc.stdin.end();
    return x;
  }

  private async *follow(
    x: FakeExecution,
    fromOffset: number,
    cap: number | undefined,
    kind: 'run' | 'attach'
  ) {
    const wrap = (event: ExecEvent) =>
      kind === 'run'
        ? create(RunResponseSchema, { event })
        : create(AttachResponseSchema, { event });
    const sent: Record<number, number> = { 1: fromOffset, 2: fromOffset };
    let total = 0;
    let truncated = false;
    yield wrap(
      create(ExecEventSchema, {
        event: {
          case: 'started',
          value: { executionId: x.id, startedAtUnixMs: BigInt(x.startedMs) },
        },
      })
    );
    for (;;) {
      const done = x.state !== ExecutionState.RUNNING;
      const pending = [1, 2]
        .filter(w => x.out[w].length > sent[w])
        .map(w => ({ w, off: sent[w], data: Buffer.from(x.out[w].subarray(sent[w])) }));
      if (pending.length === 0 && !done) {
        await x.changed();
        continue;
      }
      for (const { w, off, data } of pending) {
        sent[w] = off + data.length;
        if (cap !== undefined && total + data.length > cap) {
          truncated = true;
          continue;
        }
        total += data.length;
        if (this.b.dropStreamAfter !== undefined && total > this.b.dropStreamAfter) {
          this.b.dropStreamAfter = undefined;
          throw new ConnectError('injected stream drop', Code.Unavailable);
        }
        yield wrap(
          create(ExecEventSchema, {
            event: { case: 'output', value: { stream: w, data, offset: BigInt(off) } },
          })
        );
      }
      if (done && [1, 2].every(w => x.out[w].length <= sent[w])) {
        yield wrap(x.exitedEvent(truncated));
        return;
      }
    }
  }

  async *run(req: { spec?: CommandSpec }, o?: Opts) {
    this.auth('run', o);
    if (req.spec!.stdin.length) {
      throw new ConnectError(
        'Run does not accept inline stdin; use SendInput',
        Code.InvalidArgument
      );
    }
    const x = this.spawnExecution(req.spec!, false);
    yield* this.follow(x, 0, this.b.runCap, 'run');
  }

  async *attach(req: { executionId: string; fromOffset: bigint }, o?: Opts) {
    this.auth('attach', o);
    yield* this.follow(this.exec(req.executionId), Number(req.fromOffset), undefined, 'attach');
  }

  private exec(id: string): FakeExecution {
    const x = this.b.executions.get(id);
    if (!x) throw new ConnectError(`execution ${id} not found`, Code.NotFound);
    return x;
  }

  async start(req: { spec?: CommandSpec }, o?: Opts) {
    this.auth('start', o);
    if (req.spec!.stdin.length) {
      throw new ConnectError(
        'Start does not accept inline stdin; use SendInput',
        Code.InvalidArgument
      );
    }
    return create(StartResponseSchema, { execution: this.spawnExecution(req.spec!, true).proto() });
  }

  async get(req: { executionId: string }, o?: Opts) {
    this.auth('get', o);
    return create(GetResponseSchema, { execution: this.exec(req.executionId).proto() });
  }

  async list(_req: unknown, o?: Opts) {
    this.auth('list', o);
    return create(ListResponseSchema, {
      executions: [...this.b.executions.values()].map(x => x.proto()),
    });
  }

  async wait(req: { executionId: string; deadlineMs: number }, o?: Opts) {
    this.auth('wait', o);
    const x = this.exec(req.executionId);
    const deadline = req.deadlineMs ? Date.now() + req.deadlineMs : Infinity;
    while (x.state === ExecutionState.RUNNING && Date.now() < deadline) {
      await Promise.race([
        x.changed(),
        new Promise(r => setTimeout(r, Math.min(50, deadline - Date.now()))),
      ]);
    }
    return create(WaitResponseSchema, { execution: x.proto() });
  }

  async sendInput(req: { executionId: string; data: Uint8Array; closeStdin: boolean }, o?: Opts) {
    this.auth('send_input', o);
    const x = this.exec(req.executionId);
    const stdin = x.proc!.stdin;
    if (x.state !== ExecutionState.RUNNING) {
      // sandboxd answers this when the command ends during the call.
      if (this.b.endsDuringSend) {
        throw new ConnectError('execution is not reading stdin', Code.Unavailable);
      }
      throw new ConnectError('execution is not running', Code.FailedPrecondition);
    }
    // Like sandboxd: take what fits into a pipe of 64 KiB, and close only after all of it.
    const taken = Math.min(req.data.length, 65536 - stdin.writableLength);
    if (req.data.length && taken <= 0) {
      throw new ConnectError('execution stdin pipe is full', Code.ResourceExhausted);
    }
    // Copied, since the caller may reuse its buffer before the command reads it.
    if (taken) stdin.write(Buffer.from(req.data.subarray(0, taken)));
    x.stdinBytes += taken;
    if (taken < req.data.length && this.b.abortsShortWrites) {
      throw new ConnectError('only a part of the input was written', Code.Aborted);
    }
    if (req.closeStdin && taken === req.data.length) stdin.end();
    return create(SendInputResponseSchema, { stdinBytes: BigInt(x.stdinBytes) });
  }

  async signal(req: { executionId: string; signal: Signal }, o?: Opts) {
    this.auth('signal', o);
    const x = this.exec(req.executionId);
    if (x.proc && x.state === ExecutionState.RUNNING) {
      x.proc.kill(req.signal === Signal.KILL ? 'SIGKILL' : 'SIGTERM');
      while (x.state === ExecutionState.RUNNING) await x.changed();
    }
    return create(SignalResponseSchema, { execution: x.proto() });
  }
}

/** `data.v1` over the sandbox's workspace directory (jailed). */
class FakeData {
  private root: string;
  private exec: FakeExec;
  constructor(
    private readonly b: FakeBackend,
    sid: string
  ) {
    this.root = realpathSync(b.workspace(sid));
    this.exec = new FakeExec(b, sid);
  }

  private path(rel: string): string {
    const p = resolve(this.root, rel.replace(/^\/+/, ''));
    if (p !== this.root && !p.startsWith(this.root + sep)) {
      throw new ConnectError('path escapes the workspace', Code.PermissionDenied);
    }
    return p;
  }

  private meta(p: string) {
    const st = lstatSync(p);
    return create(FileMetadataSchema, {
      path: relative(this.root, p),
      name: p.split(sep).pop()!,
      type: st.isDirectory() ? FileType.DIRECTORY : FileType.FILE,
      sizeBytes: BigInt(st.size),
      mode: st.mode & 0o777,
      modifiedAtUnixMs: BigInt(Math.trunc(st.mtimeMs)),
    });
  }

  private existing(rel: string): string {
    const p = this.path(rel);
    try {
      lstatSync(p);
    } catch {
      throw new ConnectError(`${rel} not found`, Code.NotFound);
    }
    return p;
  }

  async *readFileStream(req: { path: string }, o?: Opts) {
    this.exec.auth('read_file_stream', o);
    const data = readFileSync(this.existing(req.path));
    for (let off = 0; off < data.length; off += 65536) {
      yield create(ReadFileStreamResponseSchema, {
        data: data.subarray(off, off + 65536),
        offset: BigInt(off),
      });
    }
    yield create(ReadFileStreamResponseSchema, { eof: true, offset: BigInt(data.length) });
  }

  async writeFileStream(requests: AsyncIterable<WriteFileStreamRequest>, o?: Opts) {
    this.exec.auth('write_file_stream', o);
    let p: string | undefined;
    let append = false;
    const parts: Buffer[] = [];
    for await (const chunk of requests) {
      p = this.path(chunk.path);
      append = chunk.append;
      parts.push(Buffer.from(chunk.data));
    }
    if (!p) throw new ConnectError('empty write', Code.InvalidArgument);
    mkdirSync(resolve(p, '..'), { recursive: true });
    const data = Buffer.concat(parts).subarray(0, this.b.writeCap);
    writeFileSync(p, data, { flag: append ? 'a' : 'w' });
    const metadata = this.meta(p);
    if (this.b.hidesWrites) rmSync(p);
    return create(WriteFileStreamResponseSchema, { metadata });
  }

  async listDirectory(req: { path: string; recursive: boolean }, o?: Opts) {
    this.exec.auth('list_directory', o);
    const base = this.existing(req.path || '.');
    const walk = (dir: string): string[] =>
      readdirSync(dir, { withFileTypes: true }).flatMap(e => {
        const full = join(dir, e.name);
        return e.isDirectory() && req.recursive ? [full, ...walk(full)] : [full];
      });
    return create(ListDirectoryResponseSchema, {
      entries: walk(base)
        .sort()
        .map(p => this.meta(p)),
    });
  }

  async statPath(req: { path: string }, o?: Opts) {
    this.exec.auth('stat_path', o);
    return create(StatPathResponseSchema, { metadata: this.meta(this.existing(req.path)) });
  }

  async makeDirectory(req: { path: string }, o?: Opts) {
    this.exec.auth('make_directory', o);
    const p = this.path(req.path);
    mkdirSync(p, { recursive: true });
    return create(MakeDirectoryResponseSchema, { metadata: this.meta(p) });
  }

  async removePath(req: { path: string }, o?: Opts) {
    this.exec.auth('remove_path', o);
    const p = this.path(req.path);
    try {
      lstatSync(p);
    } catch {
      return create(RemovePathResponseSchema, { removed: false });
    }
    rmSync(p, { recursive: true, force: true });
    return create(RemovePathResponseSchema, { removed: true });
  }
}

export interface FakeOptions {
  apiKey?: string;
  /** get_sandbox polls before a new sandbox reports running. */
  readyAfter?: number;
  /** Seconds a data-plane grant stays valid. */
  tokenTtl?: number;
}

/**
 * Any unary RPC of a cloud service: records the request, returns the scripted reply.
 * `backend.cloudReplies[method]` is a response message, or plain JSON for services whose
 * response is a single `json` Value. Unscripted methods return an empty response.
 */
function fakeService<T>(backend: FakeBackend, response: (init?: object) => Message): T {
  return new Proxy(
    {},
    {
      get:
        (_target, name: string) =>
        async (req: Message, options?: { headers?: Record<string, string> }) => {
          const method = name.replace(/[A-Z]/g, c => `_${c.toLowerCase()}`);
          backend.faults.check(method);
          if (options?.headers?.['x-api-key'] !== backend.apiKey) {
            throw new ConnectError('bad api key', Code.Unauthenticated);
          }
          backend.cloudCalls.push({ method, request: req });
          const reply = backend.cloudReplies.get(method);
          if (reply === undefined) return response();
          if (typeof reply === 'object' && reply !== null && '$typeName' in reply) return reply;
          return response({ json: fromJson(ValueSchema, reply as JsonValue) });
        },
    }
  ) as T;
}

export class FakeBackend implements Backend {
  readonly apiKey: string;
  readyAfter: number;
  /** A server that holds an access request until the sandbox runs. */
  waitsForStart = false;
  readonly tokenTtl: number;
  readonly faults = new Faults();
  /** SendInput to a command that has ended answers `unavailable`. */
  endsDuringSend = false;
  /** SendInput that takes only a part answers `aborted`. */
  abortsShortWrites = false;
  /** As when a volume is mounted over a written file. */
  hidesWrites = false;
  /** Bytes kept of each file write. */
  writeCap?: number;
  readonly sandboxes = new Map<string, Sandbox>();
  readonly snapshots = new Map<string, Snapshot[]>();
  readonly policyRules = new Map<string, string>();
  readonly replies = new Map<string, CreateSandboxResponse>();
  readonly tokens = new Map<string, string>();
  readonly desktopTokens = new Map<string, string>();
  /** display -> the `x-zeish-window-owner` value its calls must carry. */
  readonly displayOwners = new Map<string, string>();
  readonly executions = new Map<string, FakeExecution>();
  /** Idempotency keys seen by create_sandbox, in order (including retried calls). */
  readonly createKeys: string[] = [];
  runCap: number | undefined = 8 << 20;
  dropStreamAfter: number | undefined;
  readonly root: string;
  private readonly tmp: string;
  private readonly polls = new Map<string, number>();
  readonly control: ControlApi;
  readonly templates: TemplatesApi;
  readonly policies: PoliciesApi;
  readonly secrets: SecretsApi;
  readonly sshKeys: SshKeysApi;
  readonly access: AccessApi;
  readonly resources: ResourcesApi;
  readonly files: FilesApi;
  readonly organizations: OrganizationsApi;
  readonly usage: UsageApi;
  readonly billing: BillingApi;
  readonly limits: LimitsApi;
  readonly audit: AuditApi;
  readonly users: UsersApi;
  readonly support: SupportApi;
  readonly auth: AuthApi;
  /** Cloud-service requests in call order, by snake_case method name. */
  readonly cloudCalls: { method: string; request: any }[] = [];
  readonly cloudReplies = new Map<string, unknown>();

  constructor(options: FakeOptions = {}) {
    this.apiKey = options.apiKey ?? 'test-key';
    this.readyAfter = options.readyAfter ?? 1;
    this.tokenTtl = options.tokenTtl ?? 600;
    this.tmp = realpathSync(mkdtempSync(join(tmpdir(), 'zeish-fake-')));
    this.root = join(this.tmp, 'root');
    mkdirSync(this.root);
    // Methods FakeControl lacks are recorded and answered from `cloudReplies`.
    const control = new FakeControl(this) as unknown as Record<string, unknown>;
    const recordedControl = fakeService<Record<string, unknown>>(this, init =>
      create(UpdateSandboxResponseSchema, init)
    );
    this.control = new Proxy(control, {
      get: (target, name: string) => (name in target ? target[name] : recordedControl[name]),
    }) as unknown as ControlApi;
    // Reads are canned; writes and versions are recorded and answered from `cloudReplies`.
    const templates = new FakeTemplates(this) as unknown as Record<string, unknown>;
    const recorded = fakeService<Record<string, unknown>>(this, init =>
      create(CreateTemplateResponseSchema, init)
    );
    this.templates = new Proxy(templates, {
      get: (target, name: string) => (name in target ? target[name] : recorded[name]),
    }) as unknown as TemplatesApi;
    const policies = new FakePolicies(this) as unknown as Record<string, unknown>;
    const recordedPolicies = fakeService<Record<string, unknown>>(this, init =>
      create(InternetPolicyResponseSchema, init)
    );
    this.policies = new Proxy(policies, {
      get: (target, name: string) => (name in target ? target[name] : recordedPolicies[name]),
    }) as unknown as PoliciesApi;
    this.secrets = fakeService(this, init => create(SecretsResponseSchema, init));
    this.sshKeys = fakeService(this, init => create(SshKeysResponseSchema, init));
    this.access = fakeService(this, init => create(ProgrammaticAccessResponseSchema, init));
    this.resources = fakeService(this, init => create(CreateNetworkResponseSchema, init));
    this.files = fakeService(this, init => create(FilesResponseSchema, init));
    this.organizations = fakeService(this, init => create(OrganizationsResponseSchema, init));
    this.usage = fakeService(this, init => create(UsageResponseSchema, init));
    this.billing = fakeService(this, init => create(BillingResponseSchema, init));
    this.limits = fakeService(this, init => create(UpdateOrganizationLimitsResponseSchema, init));
    this.audit = fakeService(this, init => create(AuditResponseSchema, init));
    this.users = fakeService(this, init => create(UsersResponseSchema, init));
    this.support = fakeService(this, init => create(SupportResponseSchema, init));
    this.auth = fakeService(this, init => create(AuthResponseSchema, init));
  }

  newSandbox(name: string, templateId: string, labels: Record<string, string>): Sandbox {
    const sb = create(SandboxSchema, {
      id: `sbx-${randomUUID().slice(0, 8)}`,
      name,
      templateId,
      guestOs: templateId === 'windows' ? 'windows' : 'linux',
      labels,
      status: SandboxState.CREATING,
      createdAt: now(),
    });
    this.sandboxes.set(sb.id, sb);
    mkdirSync(this.workspace(sb.id), { recursive: true });
    return sb;
  }

  snapshotsOf(sandboxId: string): Snapshot[] {
    let list = this.snapshots.get(sandboxId);
    if (!list) this.snapshots.set(sandboxId, (list = []));
    return list;
  }

  advance(sb: Sandbox): void {
    const n = (this.polls.get(sb.id) ?? 0) + 1;
    this.polls.set(sb.id, n);
    if (sb.status === SandboxState.CREATING && n >= this.readyAfter) sb.status = RUNNING;
  }

  workspace(sandboxId: string): string {
    return join(this.tmp, 'ws', sandboxId);
  }

  dataPlane(url: string): DataPlane {
    const sid = url.replace('fake://', '');
    // Data methods FakeData lacks are recorded and answered from `cloudReplies`.
    const data = new FakeData(this, sid) as unknown as Record<string, unknown>;
    const recordedData = new Proxy(
      {},
      {
        get: (_target, name: string) => async (req: unknown) => {
          const method = name.replace(/[A-Z]/g, c => `_${c.toLowerCase()}`);
          this.faults.check(`data.${method}`);
          this.cloudCalls.push({ method, request: req });
          return this.cloudReplies.get(method);
        },
      }
    ) as Record<string, unknown>;
    return {
      exec: new FakeExec(this, sid),
      events: new FakeEvents(this, sid),
      desktop: fakeDesktop(this, sid),
      data: new Proxy(data, {
        get: (target, name: string) => (name in target ? target[name] : recordedData[name]),
      }),
    } as unknown as DataPlane;
  }

  /** Rotate every data-plane token server-side (cached client tokens now fail). */
  expireTokens(): void {
    for (const key of this.tokens.keys())
      this.tokens.set(key, `rotated-${randomUUID().slice(0, 6)}`);
  }

  async close(): Promise<void> {
    for (const x of this.executions.values()) {
      if (x.proc && x.state === ExecutionState.RUNNING) x.proc.kill('SIGKILL');
    }
    rmSync(this.tmp, { recursive: true, force: true });
  }
}
