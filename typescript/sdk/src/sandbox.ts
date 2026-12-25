/** Sandboxes: lifecycle on the control plane, and the per-sandbox data-plane session. */
import { create } from '@bufbuild/protobuf';
import { randomUUID } from 'node:crypto';
import { InternetPolicyRequestSchema } from './gen/zeish/cloud/control/v1/internet_policy_pb.js';
import {
  AddPortRequestSchema,
  CloseDesktopForkRequestSchema,
  CreateDesktopAccessRequestSchema,
  CreateTunnelAccessRequestSchema,
  GetMetricsRequestSchema,
  IngressAccessPolicy,
  IngressProtocol,
  LogSortDirection,
  OpenDesktopForkRequestSchema,
  QueryLogsRequestSchema,
  SyncSshKeysRequestSchema,
  UpdateSandboxRequestSchema,
  CloneSandboxRequestSchema,
  CreateSandboxRequestSchema,
  CreateSnapshotRequestSchema,
  DeleteSandboxRequestSchema,
  DeleteSnapshotRequestSchema,
  CreatePreviewCodeRequestSchema,
  GetSandboxRequestSchema,
  GetTerminalUrlRequestSchema,
  KillSandboxRequestSchema,
  ListEventsRequestSchema,
  ListLogsRequestSchema,
  SharePortRequestSchema,
  ListSandboxesRequestSchema,
  ListSnapshotsRequestSchema,
  PauseSandboxRequestSchema,
  ResumeSandboxRequestSchema,
  SandboxState,
  StartSandboxRequestSchema,
  StopSandboxRequestSchema,
  type CreateSandboxRequest,
  type Sandbox as ProtoSandbox,
  type Snapshot,
} from './gen/zeish/sandbox/control/v1/control_pb.js';
import { EventKind, WatchEventsRequestSchema } from './gen/zeish/events/v1/events_pb.js';
import { ListRequestSchema } from './gen/zeish/sandbox/exec/v1/exec_pb.js';
import { DataAccess, type Host } from './data-access.js';
import {
  InvalidRequestError,
  NotFoundError,
  NotSupportedError,
  ReadyTimeoutError,
  UnavailableError,
  ZeishError,
} from './errors.js';
import { Exec } from './exec.js';
import { Desktop } from './desktop.js';
import { Artifacts, Files } from './files.js';
import {
  DEFAULT_TTL_SECONDS,
  EPHEMERAL_LABEL,
  MAX_GROUP_SIZE,
  MAX_TTL_SECONDS,
  READY_POLL_INITIAL_MS,
  READY_POLL_MAX_MS,
  READY_POLL_STEADY_MS,
  SNAPSHOT_TIMEOUT_MS,
  TERMINAL_STATES,
  TTL_LABEL,
} from './spec.js';
import { sleep } from './transport.js';

// -- models ---------------------------------------------------------------------------

export interface SandboxInfo {
  id: string;
  name: string;
  /** "creating" | "starting" | "running" | "paused" | ... (SandboxState, lower-case). */
  status: string;
  templateId: string;
  region: string;
  labels: Record<string, string>;
  cpu: number;
  memoryMb: number;
  createdAt: string;
  lastError: string;
  /** Such as "linux"; empty when the server does not say. */
  guestOs: string;
}

export interface SnapshotInfo {
  id: string;
  sandboxId: string;
  name: string;
  /** "pending" | "ready" | "deleted" */
  status: string;
  createdAt: string;
}

export interface LogEntry {
  timestamp: string;
  service: string;
  message: string;
}

export interface LogRecord {
  id: string;
  timestamp: string;
  /** `app` or `console`. */
  source: string;
  /** `stdout`, `stderr` or `console`. */
  stream: string;
  level: string;
  message: string;
  attributes: Record<string, string>;
}

export interface LogPage {
  records: LogRecord[];
  /** Empty when there are no more records. */
  nextCursor: string;
  backend: string;
  start: string;
  end: string;
  histogram: { start: string; counts: Record<string, bigint> }[];
  /** Facet name to value counts. */
  facets: Record<string, Record<string, bigint>>;
}

export interface TunnelAccess {
  wsUrl: string;
  token: string;
  expiresAt: string;
}

export interface DesktopAccess {
  token: string;
  expiresAt: string;
  desktopRpcUrl: string;
  vncUrl: string;
  cdpUrl: string;
  display: string;
}

export interface DesktopFork {
  token: string;
  expiresAt: string;
  desktopRpcUrl: string;
  desktopSessionBaseUrl: string;
  scope: string;
  ownerToken: string;
  hint: string;
  /** Set by `closeDesktopFork`. */
  display?: string;
}

export interface UpdateOptions {
  name?: string;
  templateId?: string;
  region?: string;
  cpu?: number;
  memory?: number;
  /** `null` detaches the network. */
  networkId?: string | null;
  /** Replaces the attached volumes; an empty array detaches them all. */
  volumeIds?: string[];
  /** Replaces the labels; an empty object clears them. */
  labels?: Record<string, string>;
  /**
   * Accepts a new machine, which a new template, cpu, memory or network needs. Everything
   * outside attached volumes is lost: files, installed packages and running processes.
   */
  allowMachineReplacement?: boolean;
}

/** A live event from `sandbox.watchEvents` (execution, desktop and lifecycle events). */
export interface RuntimeEvent {
  /** For example `execution_started` or `sandbox_stopped`. */
  kind: string;
  sandboxId: string;
  runtimeId: string;
  operationId: string;
  timestampMs: number;
  traceId: string;
  display: string;
  message: string;
  attributes: Record<string, string>;
}

export interface SandboxEvent {
  id: string;
  type: string;
  status: string;
  source: string;
  timestamp: string;
  message: string;
}

export interface PreviewCode {
  url: string;
  handoffUrl: string;
  baseUrl: string;
  code: string;
  expiresAt: string;
}

export class TemplateSource {
  constructor(readonly id: string) {}
}
export class SnapshotSource {
  constructor(readonly id: string) {}
}
export type Source = TemplateSource | SnapshotSource;

/** Sandbox egress rule. `undefined`/`null` instead of a policy inherits template/org rules. */
export class InternetPolicy {
  constructor(
    readonly mode: 'allow-all' | 'allow-list' | 'block-list',
    readonly destinations: readonly string[] = []
  ) {}

  static allowAll(): InternetPolicy {
    return new InternetPolicy('allow-all');
  }
  static denyAll(): InternetPolicy {
    return new InternetPolicy('allow-list');
  }
  /** Exact DNS hostnames only: the egress proxy rejects wildcards and IP literals. */
  static allowOnly(hostnames: readonly string[]): InternetPolicy {
    return new InternetPolicy('allow-list', hostnames);
  }
  toJSON(): { mode: string; destinations: string[] } {
    return { mode: this.mode, destinations: [...this.destinations] };
  }
}

function stateName(value: SandboxState, raw: string): string {
  const name = SandboxState[value] as string | undefined;
  return (name ?? '').toLowerCase() || (raw || 'unknown').toLowerCase();
}

function sandboxInfo(s: ProtoSandbox): SandboxInfo {
  return {
    id: s.id,
    name: s.name,
    status: stateName(s.status, s.statusRaw),
    templateId: s.templateId,
    region: s.region,
    labels: { ...s.labels },
    cpu: s.cpuCores,
    memoryMb: s.memoryMb,
    createdAt: s.createdAt,
    lastError: s.lastError,
    guestOs: s.guestOs,
  };
}

function snapshotInfo(s: Snapshot): SnapshotInfo {
  return {
    id: s.id,
    sandboxId: s.sandboxId,
    name: s.displayName,
    status: s.status,
    createdAt: s.createdAt,
  };
}

/** "No live runtime", and proxyd's 404 and 503 until routes converge. */
function isNotReachable(error: unknown): error is Error {
  return (
    error instanceof UnavailableError ||
    error instanceof InvalidRequestError ||
    error instanceof NotFoundError
  );
}

// -- sandbox --------------------------------------------------------------------------

/** A sandbox handle. `await using sb = ...` destroys it on scope exit. */
export class Sandbox {
  readonly exec: Exec;
  readonly files: Files;
  readonly artifacts: Artifacts;
  readonly desktop: Desktop;
  private readonly access: DataAccess;
  private current: ProtoSandbox;

  /** @internal Use `zeish.sandboxes.create()` or `.get()`. */
  constructor(
    private readonly client: SandboxHost,
    proto: ProtoSandbox
  ) {
    this.current = proto;
    this.access = new DataAccess(client, proto.id, proto.guestOs);
    this.exec = new Exec(this.access, { env: {} });
    this.files = new Files(this.access);
    this.artifacts = new Artifacts(this.access);
    this.desktop = new Desktop(this.access);
  }

  get id(): string {
    return this.current.id;
  }
  get info(): SandboxInfo {
    return sandboxInfo(this.current);
  }
  /** The latest generated protobuf message, for fields the SDK doesn't surface. */
  get proto(): ProtoSandbox {
    return this.current;
  }

  async [Symbol.asyncDispose](): Promise<void> {
    await this.destroy();
  }

  async refresh(): Promise<SandboxInfo> {
    const resp = await this.client.control('get_sandbox', o =>
      this.client.backend.control.getSandbox(create(GetSandboxRequestSchema, { id: this.id }), o)
    );
    this.current = resp.sandbox!;
    return this.info;
  }

  /** Wait until the sandbox is running and its guest agent answers. */
  async waitReady(options: { timeoutMs?: number } = {}): Promise<this> {
    const budget = options.timeoutMs ?? this.client.options.readyTimeoutMs;
    let pending = `sandbox ${this.id} control plane`;
    let cancelled = false;
    const steadyUntil = performance.now() + READY_POLL_STEADY_MS;
    let delay = READY_POLL_INITIAL_MS;

    const pause = async (): Promise<void> => {
      await sleep(delay);
      if (cancelled) throw new ReadyTimeoutError(`timed out waiting: ${pending}`);
      if (performance.now() >= steadyUntil) delay = Math.min(delay * 2, READY_POLL_MAX_MS);
    };

    /** Whether the server waited for the start and sent its access with the answer. */
    const waitOnServer = async (): Promise<boolean> => {
      try {
        const started = await this.access.waitForStart();
        if (!started) return false;
        this.current = started;
        return this.info.status === 'running';
      } catch (error) {
        // It has no machine yet, or did not start. The status says which.
        if (isNotReachable(error)) return false;
        throw error;
      }
    };

    const probeUntilReady = async (): Promise<this> => {
      pending = `sandbox ${this.id} start`;
      // The access from before a restart may name another address.
      let fresh = !(await waitOnServer());
      let status: string;
      while ((status = this.info.status) !== 'running') {
        // A stopped sandbox with an error is one whose start was refused.
        const refused = status === 'stopped' && this.info.lastError;
        if (TERMINAL_STATES.has(status) || refused) {
          throw new InvalidRequestError(
            `sandbox ${this.id} is ${status}: ${this.info.lastError || 'no error reported'}`,
            { code: 'failed_precondition' }
          );
        }
        pending = `sandbox ${this.id} stuck in ${status}`;
        await pause();
        await this.refresh();
      }
      pending = `sandbox ${this.id} data plane`;
      for (;;) {
        let detail: string;
        try {
          await this.access.grant(fresh);
          fresh = false;
          // Answered by the guest agent. A command would start a process, which
          // takes Windows more than half a second.
          await this.access.unary(
            'exec.list',
            (plane, o) => plane.exec.list(create(ListRequestSchema, { runningOnly: true }), o),
            { retry: false }
          );
          return this;
        } catch (error) {
          // A connection that a proxy closes meanwhile has no class of its own.
          const unclassified = error instanceof ZeishError && error.constructor === ZeishError;
          if (isNotReachable(error) || unclassified) {
            detail = error.message;
          } else {
            throw error;
          }
        }
        pending = `sandbox ${this.id} data plane: ${detail}`;
        await pause();
        fresh ||= performance.now() >= steadyUntil;
      }
    };

    let timer: NodeJS.Timeout | undefined;
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(
        () => reject(new ReadyTimeoutError(`timed out waiting: ${pending}`)),
        budget
      );
    });
    const probing = probeUntilReady();
    probing.catch(() => undefined); // a probe that loses the race must not become unhandled
    try {
      return await Promise.race([probing, timeout]);
    } finally {
      cancelled = true;
      clearTimeout(timer);
    }
  }

  /** @internal Wait on a newly created sandbox and clean it up on failure. */
  async readyOrDestroy(): Promise<this> {
    try {
      return await this.waitReady();
    } catch (error) {
      try {
        await this.destroy();
      } catch (cleanupError) {
        process.emitWarning(
          `Could not delete sandbox ${this.id} after readiness failed: ${String(cleanupError)}`
        );
      }
      throw error;
    }
  }

  /** Delete the sandbox. Deleting one that's already gone is not an error. */
  async destroy(): Promise<void> {
    try {
      await this.client.control('delete_sandbox', o =>
        this.client.backend.control.deleteSandbox(
          create(DeleteSandboxRequestSchema, { id: this.id }),
          o
        )
      );
    } catch (error) {
      if (!(error instanceof NotFoundError)) throw error;
    }
    this.client.forget(this.id);
  }

  async stop(): Promise<SandboxInfo> {
    return this.lifecycle('stop_sandbox', o =>
      this.client.backend.control.stopSandbox(create(StopSandboxRequestSchema, { id: this.id }), o)
    );
  }
  async start(): Promise<SandboxInfo> {
    return this.lifecycle('start_sandbox', o =>
      this.client.backend.control.startSandbox(
        create(StartSandboxRequestSchema, { id: this.id }),
        o
      )
    );
  }
  async pause(): Promise<SandboxInfo> {
    return this.lifecycle('pause_sandbox', o =>
      this.client.backend.control.pauseSandbox(
        create(PauseSandboxRequestSchema, { id: this.id }),
        o
      )
    );
  }
  async resume(): Promise<SandboxInfo> {
    return this.lifecycle('resume_sandbox', o =>
      this.client.backend.control.resumeSandbox(
        create(ResumeSandboxRequestSchema, { id: this.id }),
        o
      )
    );
  }

  private async lifecycle(
    context: string,
    fn: (o: import('./transport.js').CallOptions) => Promise<{ sandbox?: ProtoSandbox }>
  ): Promise<SandboxInfo> {
    const resp = await this.client.control(context, fn);
    if (resp.sandbox) this.current = resp.sandbox;
    return this.info;
  }

  /** Snapshot the running sandbox (it keeps running afterwards). */
  async snapshot(
    name?: string,
    options: { wait?: boolean; timeoutMs?: number } = {}
  ): Promise<SnapshotInfo> {
    const timeoutMs = options.timeoutMs ?? SNAPSHOT_TIMEOUT_MS;
    const resp = await this.client.control(
      'create_snapshot',
      o =>
        this.client.backend.control.createSnapshot(
          create(CreateSnapshotRequestSchema, {
            id: this.id,
            displayName: name ?? `snap-${randomUUID().slice(0, 8)}`,
          }),
          o
        ),
      { timeoutMs }
    );
    let snap = snapshotInfo(resp.snapshot!);
    const deadline = Date.now() + timeoutMs;
    while ((options.wait ?? true) && snap.status === 'pending') {
      if (Date.now() + 1000 > deadline)
        throw new ReadyTimeoutError(`timed out waiting: snapshot ${snap.id} pending`);
      await sleep(1000);
      snap = (await this.snapshots()).find(s => s.id === snap.id) ?? snap;
    }
    return snap;
  }

  async snapshots(): Promise<SnapshotInfo[]> {
    const resp = await this.client.control('list_snapshots', o =>
      this.client.backend.control.listSnapshots(
        create(ListSnapshotsRequestSchema, { id: this.id }),
        o
      )
    );
    return resp.snapshots.map(snapshotInfo);
  }

  async deleteSnapshot(snapshotId: string): Promise<void> {
    await this.client.control('delete_snapshot', o =>
      this.client.backend.control.deleteSnapshot(
        create(DeleteSnapshotRequestSchema, { id: this.id, snapshotId }),
        o
      )
    );
  }

  /** Force-stop the sandbox without a graceful shutdown. */
  async kill(): Promise<SandboxInfo> {
    return this.lifecycle('kill_sandbox', o =>
      this.client.backend.control.killSandbox(create(KillSandboxRequestSchema, { id: this.id }), o)
    );
  }

  /** Short-lived browser terminal URL (empty when unavailable). */
  async terminalUrl(): Promise<string> {
    const resp = await this.client.control('get_terminal_url', o =>
      this.client.backend.control.getTerminalUrl(
        create(GetTerminalUrlRequestSchema, { id: this.id }),
        o
      )
    );
    return resp.url;
  }

  /** Mint a preview URL for a port served inside the sandbox. */
  async previewCode(
    port: number,
    options: { path?: string; ttlSeconds?: number } = {}
  ): Promise<PreviewCode> {
    const resp = await this.client.control('create_preview_code', o =>
      this.client.backend.control.createPreviewCode(
        create(CreatePreviewCodeRequestSchema, {
          id: this.id,
          port,
          path: options.path ?? '',
          ttlSeconds: options.ttlSeconds ?? 0,
        }),
        o
      )
    );
    return {
      url: resp.url,
      handoffUrl: resp.handoffUrl,
      baseUrl: resp.baseUrl,
      code: resp.code,
      expiresAt: resp.expiresAt,
    };
  }

  /** Set who can reach a port: "org" or "public". */
  async sharePort(port: number, policy: 'org' | 'public'): Promise<SandboxInfo> {
    return this.lifecycle('share_port', o =>
      this.client.backend.control.sharePort(
        create(SharePortRequestSchema, { id: this.id, port, policy }),
        o
      )
    );
  }

  /**
   * Change the given settings. `networkId: null` detaches the network; `volumeIds` and
   * `labels` replace the current sets (an empty value clears them). A change that needs a new
   * machine is refused unless `allowMachineReplacement` is set.
   */
  async update(options: UpdateOptions): Promise<SandboxInfo> {
    const { allowMachineReplacement, ...changes } = options;
    if (Object.values(changes).every(v => v === undefined)) {
      throw new TypeError('nothing to update; pass at least one field');
    }
    const req = create(UpdateSandboxRequestSchema, {
      id: this.id,
      name: options.name,
      templateId: options.templateId,
      region: options.region,
      cpu: options.cpu,
      memory: options.memory,
      networkId: options.networkId ?? undefined,
      clearNetworkId: options.networkId === null,
      volumeIds: options.volumeIds,
      setVolumeIds: options.volumeIds !== undefined,
      labels: options.labels,
      setLabels: options.labels !== undefined,
      allowMachineReplacement,
    });
    return this.lifecycle('update_sandbox', o => this.client.backend.control.updateSandbox(req, o));
  }

  /**
   * Add your SSH keys and those of its creator to the running sandbox, and remove keys deleted
   * from an account in your organization. Its machine and files stay.
   */
  async syncSshKeys(): Promise<SandboxInfo> {
    return this.lifecycle('sync_ssh_keys', o =>
      this.client.backend.control.syncSshKeys(create(SyncSshKeysRequestSchema, { id: this.id }), o)
    );
  }

  /**
   * Expose a port. `protocol` is "tcp" (default) or "udp"; `access` is "org" (default) or
   * "public". A zero `externalPort` lets the platform choose.
   */
  async addPort(
    internalPort: number,
    options: { externalPort?: number; protocol?: 'tcp' | 'udp'; access?: 'org' | 'public' } = {}
  ): Promise<SandboxInfo> {
    const protocol = options.protocol ?? 'tcp';
    const access = options.access ?? 'org';
    if (!['tcp', 'udp'].includes(protocol) || !['org', 'public'].includes(access)) {
      throw new TypeError('protocol is tcp or udp; access is org or public');
    }
    const req = create(AddPortRequestSchema, {
      id: this.id,
      internalPort,
      externalPort: options.externalPort ?? 0,
      protocol: protocol === 'udp' ? IngressProtocol.UDP : IngressProtocol.TCP,
      accessPolicy: access === 'public' ? IngressAccessPolicy.PUBLIC : IngressAccessPolicy.ORG,
    });
    return this.lifecycle('add_port', o => this.client.backend.control.addPort(req, o));
  }

  /**
   * Search stored logs. `query` takes free text, "quoted phrases", `-term` and
   * `source:`/`stream:`/`level:` filters. `start` and `end` are RFC 3339; pass the previous
   * page's `nextCursor` as `cursor` for the next page.
   */
  async queryLogs(
    query = '',
    options: {
      start?: string;
      end?: string;
      limit?: number;
      ascending?: boolean;
      cursor?: string;
      histogramBuckets?: number;
    } = {}
  ): Promise<LogPage> {
    const req = create(QueryLogsRequestSchema, {
      id: this.id,
      query,
      start: options.start ?? '',
      end: options.end ?? '',
      limit: options.limit ?? 0,
      direction: options.ascending ? LogSortDirection.ASCENDING : LogSortDirection.DESCENDING,
      cursor: options.cursor ?? '',
      histogramBuckets: options.histogramBuckets ?? 0,
    });
    const resp = await this.client.control('query_logs', o =>
      this.client.backend.control.queryLogs(req, o)
    );
    return {
      records: resp.records.map(r => ({
        id: r.id,
        timestamp: r.timestamp,
        source: r.source,
        stream: r.stream,
        level: r.level,
        message: r.message,
        attributes: { ...r.attributes },
      })),
      nextCursor: resp.nextCursor,
      backend: resp.backend,
      start: resp.start,
      end: resp.end,
      histogram: resp.histogram.map(b => ({ start: b.start, counts: { ...b.counts } })),
      facets: Object.fromEntries(
        resp.facets.map(f => [f.name, Object.fromEntries(f.values.map(v => [v.value, v.count]))])
      ),
    };
  }

  /**
   * Resource metrics as decoded JSON. `from`/`to` are RFC 3339; `step` a duration such as
   * "1m".
   */
  async metrics(options: { from?: string; to?: string; step?: string } = {}): Promise<unknown> {
    const req = create(GetMetricsRequestSchema, {
      id: this.id,
      from: options.from ?? '',
      to: options.to ?? '',
      step: options.step ?? '',
    });
    const resp = await this.client.control('get_metrics', o =>
      this.client.backend.control.getMetrics(req, o)
    );
    return resp.metricsJson ? JSON.parse(resp.metricsJson) : null;
  }

  /** A short-lived WebSocket tunnel into the sandbox. */
  async tunnelAccess(options: { ttlSeconds?: number } = {}): Promise<TunnelAccess> {
    const req = create(CreateTunnelAccessRequestSchema, {
      id: this.id,
      ttlSeconds: options.ttlSeconds ?? 0,
    });
    const r = await this.client.control('create_tunnel_access', o =>
      this.client.backend.control.createTunnelAccess(req, o)
    );
    return { wsUrl: r.wsUrl, token: r.token, expiresAt: r.expiresAt };
  }

  /** Credentials for the sandbox desktop. `display` defaults to "d1". */
  async desktopAccess(display = ''): Promise<DesktopAccess> {
    const req = create(CreateDesktopAccessRequestSchema, { id: this.id, display });
    const r = await this.client.control('create_desktop_access', o =>
      this.client.backend.control.createDesktopAccess(req, o)
    );
    return {
      token: r.token,
      expiresAt: r.expiresAt,
      desktopRpcUrl: r.desktopRpcUrl,
      vncUrl: r.vncUrl,
      cdpUrl: r.cdpUrl,
      display: r.display,
    };
  }

  /** Open a forked display. Pass the returned `ownerToken` to `closeDesktopFork`. */
  async openDesktopFork(
    options: { ownerToken?: string; viewportWidth?: number; viewportHeight?: number } = {}
  ): Promise<DesktopFork> {
    const req = create(OpenDesktopForkRequestSchema, {
      id: this.id,
      ownerToken: options.ownerToken ?? '',
      viewportWidth: options.viewportWidth ?? 0,
      viewportHeight: options.viewportHeight ?? 0,
    });
    const r = await this.client.control('open_desktop_fork', o =>
      this.client.backend.control.openDesktopFork(req, o)
    );
    return {
      token: r.token,
      expiresAt: r.expiresAt,
      desktopRpcUrl: r.desktopRpcUrl,
      desktopSessionBaseUrl: r.desktopSessionBaseUrl,
      scope: r.scope,
      ownerToken: r.ownerToken,
      hint: r.hint,
    };
  }

  async closeDesktopFork(display: string, ownerToken: string): Promise<DesktopFork> {
    const req = create(CloseDesktopForkRequestSchema, { id: this.id, display, ownerToken });
    const r = await this.client.control('close_desktop_fork', o =>
      this.client.backend.control.closeDesktopFork(req, o)
    );
    return {
      token: r.token,
      expiresAt: r.expiresAt,
      desktopRpcUrl: r.desktopRpcUrl,
      desktopSessionBaseUrl: r.desktopSessionBaseUrl,
      scope: r.scope,
      ownerToken: r.ownerToken,
      hint: r.hint,
      display: r.display,
    };
  }

  /**
   * Live events from the sandbox, until the stream ends or the caller stops iterating.
   * `afterCursor` resumes from a position.
   */
  async *watchEvents(options: { afterCursor?: string } = {}): AsyncGenerator<RuntimeEvent> {
    const req = create(WatchEventsRequestSchema, {
      sandboxId: this.id,
      afterCursor: options.afterCursor ?? '',
    });
    const stream = this.access.serverStream('events.watch_events', (plane, o) =>
      plane.events.watchEvents(req, o)
    );
    for await (const resp of stream) {
      const e = resp.event;
      if (!e) continue;
      yield {
        kind: EventKind[e.kind].toLowerCase(),
        sandboxId: e.sandboxId,
        runtimeId: e.runtimeId,
        operationId: e.operationId,
        timestampMs: Number(e.timestampUnixMs),
        traceId: e.traceId,
        display: e.display,
        message: e.message,
        attributes: { ...e.attributes },
      };
    }
  }

  /** Machine log tail. `source` is "boot" (default), "memory" or "app". */
  async logs(
    options: { limit?: number; service?: string; source?: string } = {}
  ): Promise<LogEntry[]> {
    const resp = await this.client.control('list_logs', o =>
      this.client.backend.control.listLogs(
        create(ListLogsRequestSchema, {
          id: this.id,
          limit: options.limit ?? 0,
          service: options.service ?? '',
          source: options.source ?? '',
        }),
        o
      )
    );
    return resp.entries.map(e => ({
      timestamp: e.timestamp,
      service: e.service,
      message: e.message,
    }));
  }

  async events(options: { limit?: number } = {}): Promise<SandboxEvent[]> {
    const resp = await this.client.control('list_events', o =>
      this.client.backend.control.listEvents(
        create(ListEventsRequestSchema, { id: this.id, limit: options.limit ?? 0 }),
        o
      )
    );
    return resp.events.map(e => ({
      id: e.id,
      type: e.type,
      status: e.status,
      source: e.source,
      timestamp: e.timestamp,
      message: e.message,
    }));
  }

  /** Copy this sandbox (memory and disk) into a new one. */
  async clone(options: { name?: string; wait?: boolean } = {}): Promise<Sandbox> {
    const resp = await this.client.control(
      'clone_sandbox',
      o =>
        this.client.backend.control.cloneSandbox(
          create(CloneSandboxRequestSchema, {
            id: this.id,
            name: options.name ?? `${this.info.name}-clone-${randomUUID().slice(0, 6)}`,
          }),
          o
        ),
      {
        timeoutMs: this.client.options.readyTimeoutMs,
      }
    );
    const sb = this.client.track(new Sandbox(this.client, resp.sandbox!));
    return (options.wait ?? true) ? sb.readyOrDestroy() : sb;
  }

  /** Same as `clone()`: fork a running sandbox. */
  fork(options: { name?: string; wait?: boolean } = {}): Promise<Sandbox> {
    return this.clone(options);
  }

  /** Set this sandbox's egress rule; `null` inherits the template/org rule. */
  async setInternetPolicy(policy: InternetPolicy | null): Promise<void> {
    await this.client.control('update_sandbox_policy', o =>
      this.client.backend.policies.updateSandboxPolicy(
        create(InternetPolicyRequestSchema, {
          sandboxId: this.id,
          json: policy ? JSON.stringify(policy) : 'null',
        }),
        o
      )
    );
  }
}

/** What a sandbox needs from the client (`Zeish`). */
export interface SandboxHost extends Host {
  track(sandbox: Sandbox, options?: { ephemeral?: boolean }): Sandbox;
  forget(sandboxId: string): void;
}

// -- collection API -------------------------------------------------------------------

export interface CreateOptions {
  /** Template id. Pass this or `source`. */
  template?: string;
  source?: Source;
  name?: string;
  region?: string;
  cpu?: number;
  memoryMb?: number;
  labels?: Record<string, string>;
  /** Not available at create time yet: use `sandbox.setInternetPolicy()`. */
  internet?: InternetPolicy;
  /** Destroyed by the server after `ttl` seconds and by this client when it closes. */
  ephemeral?: boolean;
  /** Seconds, with `ephemeral`. Default 3600, at most 86400. */
  ttl?: number;
  idempotencyKey?: string;
  /** Queue the create when the organization is at its concurrency limit instead of failing. */
  allowQueue?: boolean;
  /** Wait until the sandbox accepts commands. Default true. */
  wait?: boolean;
}

export class Sandboxes {
  constructor(private readonly client: SandboxHost) {}

  /** Create one sandbox from a template or a snapshot. */
  async create(options: CreateOptions): Promise<Sandbox> {
    const source = resolveSource(options.template, options.source);
    if (options.internet) {
      throw new NotSupportedError(
        'create-time internet policy is unavailable; refusing to start a sandbox ' +
          'before its requested egress policy can be enforced'
      );
    }
    const request = createRequest(
      source,
      options.name ?? `sb-${randomUUID().slice(0, 10)}`,
      options
    );
    const resp = await this.client.control(
      'create_sandbox',
      o => this.client.backend.control.createSandbox(request, o),
      {
        timeoutMs: this.client.options.readyTimeoutMs,
        idempotencyKey: options.idempotencyKey,
      }
    );
    const sb = this.client.track(new Sandbox(this.client, resp.sandbox!), {
      ephemeral: options.ephemeral,
    });
    return (options.wait ?? true) ? sb.readyOrDestroy() : sb;
  }

  /** Create `count` identical sandboxes in one server request; all or nothing. */
  async createMany(count: number, options: CreateOptions): Promise<Sandbox[]> {
    if (!Number.isInteger(count) || count < 1 || count > MAX_GROUP_SIZE)
      throw new RangeError(`count must be between 1 and ${MAX_GROUP_SIZE}`);
    const source = resolveSource(options.template, options.source);
    if (options.internet) {
      throw new NotSupportedError(
        'create-time internet policy is unavailable; refusing to start a group ' +
          'before its requested egress policy can be enforced'
      );
    }
    const request = createRequest(
      source,
      options.name ?? `grp-${randomUUID().slice(0, 8)}`,
      options,
      count
    );
    const response = await this.client.control(
      'create_sandbox',
      o => this.client.backend.control.createSandbox(request, o),
      {
        timeoutMs: this.client.options.readyTimeoutMs,
        idempotencyKey: options.idempotencyKey,
      }
    );
    let protos = [...response.sandboxes];
    if (protos.length === 0 && response.sandbox?.id) protos = [response.sandbox];
    const ephemeral = request.labels[EPHEMERAL_LABEL] === 'true';
    const sandboxes = protos.map(p =>
      this.client.track(new Sandbox(this.client, p), { ephemeral })
    );
    const destroyAll = () => Promise.allSettled(sandboxes.map(sb => sb.destroy()));
    if (sandboxes.length !== count) {
      await destroyAll();
      throw new UnavailableError(
        `CreateSandbox returned ${sandboxes.length} members for a requested group of ${count}`
      );
    }
    try {
      if (options.wait ?? true) {
        const results = await Promise.allSettled(sandboxes.map(sb => sb.waitReady()));
        const failed = results.find((r): r is PromiseRejectedResult => r.status === 'rejected');
        if (failed) throw failed.reason;
      }
      return sandboxes;
    } catch (error) {
      await destroyAll();
      throw error;
    }
  }

  async get(sandboxId: string, options: { wait?: boolean } = {}): Promise<Sandbox> {
    const resp = await this.client.control('get_sandbox', o =>
      this.client.backend.control.getSandbox(create(GetSandboxRequestSchema, { id: sandboxId }), o)
    );
    const sb = new Sandbox(this.client, resp.sandbox!);
    return options.wait ? sb.waitReady() : sb;
  }

  async list(options: { limit?: number } = {}): Promise<SandboxInfo[]> {
    const limit = options.limit ?? 100;
    const out: SandboxInfo[] = [];
    let cursor = '';
    for (;;) {
      const resp = await this.client.control('list_sandboxes', o =>
        this.client.backend.control.listSandboxes(
          create(ListSandboxesRequestSchema, {
            limit: Math.min(limit - out.length, 100),
            cursor,
          }),
          o
        )
      );
      out.push(...resp.sandboxes.map(sandboxInfo));
      cursor = resp.nextCursor;
      if (!cursor || out.length >= limit) return out;
    }
  }
}

function createRequest(
  source: Source,
  name: string,
  o: CreateOptions,
  count?: number
): CreateSandboxRequest {
  const labels = { ...o.labels };
  let ttl = o.ttl;
  if (ttl !== undefined && !o.ephemeral) throw new TypeError('ttl needs ephemeral: true');
  if (o.ephemeral) {
    ttl = ttl === undefined ? DEFAULT_TTL_SECONDS : Math.trunc(ttl);
    if (!(ttl >= 1 && ttl <= MAX_TTL_SECONDS))
      throw new RangeError(`ttl must be between 1 and ${MAX_TTL_SECONDS} seconds`);
    labels[EPHEMERAL_LABEL] = 'true';
    labels[TTL_LABEL] = String(ttl);
  }
  return create(CreateSandboxRequestSchema, {
    name,
    templateId: source instanceof TemplateSource ? source.id : '',
    region: o.region ?? '',
    cpu: o.cpu ?? 0,
    memory: o.memoryMb ?? 0,
    labels,
    ephemeral: o.ephemeral ?? false,
    ttlSeconds: ttl ?? 0,
    allowQueue: o.allowQueue ?? false,
    ...(source instanceof SnapshotSource
      ? { source: { kind: { case: 'snapshotId' as const, value: source.id } } }
      : {}),
    ...(count === undefined ? {} : { count }),
  });
}

function resolveSource(template: string | undefined, source: Source | undefined): Source {
  if (template && source) throw new TypeError('pass template or source, not both');
  if (template) return new TemplateSource(template);
  if (!source) throw new TypeError("a template is required: create({ template: '<template id>' })");
  return source;
}
