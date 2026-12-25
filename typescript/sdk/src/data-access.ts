/** Per-sandbox data-plane session: a cached access grant, auth refresh and retries. */
import { ConnectError } from '@connectrpc/connect';
import { create } from '@bufbuild/protobuf';
import {
  CreateDesktopAccessRequestSchema,
  GetSandboxAccessRequestSchema,
  type Sandbox as ProtoSandbox,
} from './gen/zeish/sandbox/control/v1/control_pb.js';
import type { ResolvedOptions } from './config.js';
import { AuthError, NotSupportedError, translate } from './errors.js';
import { ACCESS_SKEW_MS, START_WAIT_SECONDS } from './spec.js';
import { call, type Backend, type CallOptions, type DataPlane } from './transport.js';

/** What sandboxes and data access need from the client. */
export interface Host {
  readonly options: ResolvedOptions;
  readonly backend: Backend;
  /** Run one unary control-plane call with auth headers, the retry policy and error translation. */
  control<T>(
    context: string,
    fn: (options: CallOptions) => Promise<T>,
    opts?: { timeoutMs?: number; idempotencyKey?: string }
  ): Promise<T>;
}

interface Grant {
  url: string;
  token: string;
  expiresAtMs: number;
}

export class DataAccess {
  // One grant per kind: the desktop surface only accepts its own `desktop:session` credential.
  private readonly grants: { sandbox?: Grant; desktop?: Grant } = {};
  private tail: Promise<unknown> = Promise.resolve();

  readonly isLinux: boolean;

  constructor(
    private readonly host: Host,
    private readonly sandboxId: string,
    guestOs: string
  ) {
    // An older server does not name the system.
    this.isLinux = guestOs === '' || guestOs === 'linux';
  }

  /** For calls that run Linux programs in the sandbox. */
  requireLinux(feature: string): void {
    if (!this.isLinux) {
      throw new NotSupportedError(`${feature} only available on Linux sandboxes`);
    }
  }

  /** The sandbox's data plane and its bearer header; fetches a new grant when stale. */
  grant(
    force = false,
    kind: 'sandbox' | 'desktop' = 'sandbox'
  ): Promise<{ plane: DataPlane; headers: Record<string, string> }> {
    const run = async () => {
      let g = this.grants[kind];
      if (force || !g || g.expiresAtMs - Date.now() < ACCESS_SKEW_MS) {
        const fetched =
          kind === 'desktop'
            ? await this.host.control('create_desktop_access', o =>
                this.host.backend.control.createDesktopAccess(
                  create(CreateDesktopAccessRequestSchema, { id: this.sandboxId }),
                  o
                )
              )
            : await this.host.control('get_sandbox_access', o =>
                this.host.backend.control.getSandboxAccess(
                  create(GetSandboxAccessRequestSchema, { id: this.sandboxId }),
                  o
                )
              );
        const expires = Date.parse(fetched.expiresAt);
        g = {
          url: 'desktopRpcUrl' in fetched ? fetched.desktopRpcUrl : fetched.sandboxRpcUrl,
          token: fetched.token,
          expiresAtMs: Number.isNaN(expires) ? 0 : expires,
        };
        this.grants[kind] = g;
      }
      return {
        plane: this.host.backend.dataPlane(g.url),
        headers: { authorization: `Bearer ${g.token}` },
      };
    };
    const result = this.tail.then(run, run);
    this.tail = result.catch(() => undefined);
    return result;
  }

  /**
   * Asks the server to answer when the sandbox runs, and keeps the grant it sends.
   * Undefined from an older server, which answers at once.
   */
  waitForStart(): Promise<ProtoSandbox | undefined> {
    const run = async () => {
      const fetched = await this.host.control('get_sandbox_access', o =>
        this.host.backend.control.getSandboxAccess(
          create(GetSandboxAccessRequestSchema, {
            id: this.sandboxId,
            waitSeconds: START_WAIT_SECONDS,
          }),
          o
        )
      );
      if (!fetched.sandbox) return undefined;
      const expires = Date.parse(fetched.expiresAt);
      this.grants.sandbox = {
        url: fetched.sandboxRpcUrl,
        token: fetched.token,
        expiresAtMs: Number.isNaN(expires) ? 0 : expires,
      };
      return fetched.sandbox;
    };
    const result = this.tail.then(run, run);
    this.tail = result.catch(() => undefined);
    return result;
  }

  /** One unary call; a rejected token is refreshed once. */
  async unary<T>(
    label: string,
    fn: (plane: DataPlane, options: CallOptions) => Promise<T>,
    opts: {
      /** False for a request that makes an otherwise safe RPC unsafe to repeat. */
      retry?: boolean;
      rpcTimeoutMs?: number;
      desktop?: boolean;
      headers?: Record<string, string>;
    } = {}
  ): Promise<T> {
    const timeoutMs = opts.rpcTimeoutMs ?? this.host.options.requestTimeoutMs;
    for (let attempt = 0; ; attempt++) {
      const granted = await this.grant(attempt === 1, opts.desktop ? 'desktop' : 'sandbox');
      const { plane } = granted;
      const headers = { ...granted.headers, ...opts.headers };
      try {
        return await call(() => fn(plane, { headers, timeoutMs }), this.host.options, {
          context: label,
          retry: opts.retry,
        });
      } catch (error) {
        if (error instanceof AuthError && attempt === 0) continue;
        throw error;
      }
    }
  }

  /**
   * Server stream. Refreshes auth once if rejected before the first message; never
   * retries otherwise (a re-sent Run would start the command twice).
   */
  async *serverStream<T>(
    label: string,
    open: (plane: DataPlane, options: CallOptions) => AsyncIterable<T>
  ): AsyncGenerator<T> {
    for (let attempt = 0; ; attempt++) {
      const { plane, headers } = await this.grant(attempt === 1);
      let gotAny = false;
      try {
        for await (const message of open(plane, { headers })) {
          gotAny = true;
          yield message;
        }
        return;
      } catch (error) {
        const translated = translate(ConnectError.from(error), label);
        if (translated instanceof AuthError && !gotAny && attempt === 0) continue;
        throw translated;
      }
    }
  }

  /**
   * Bidirectional stream. Never retried or re-authenticated: the request stream cannot be
   * replayed.
   */
  async *bidiStream<T>(
    label: string,
    open: (plane: DataPlane, options: CallOptions) => AsyncIterable<T>
  ): AsyncGenerator<T> {
    const { plane, headers } = await this.grant();
    try {
      yield* open(plane, { headers });
    } catch (error) {
      throw translate(ConnectError.from(error), label);
    }
  }

  /** Client stream. `requests` is called afresh for each attempt. */
  async clientStream<T>(
    label: string,
    fn: (plane: DataPlane, options: CallOptions) => Promise<T>
  ): Promise<T> {
    for (let attempt = 0; ; attempt++) {
      const { plane, headers } = await this.grant(attempt === 1);
      try {
        return await fn(plane, { headers });
      } catch (error) {
        const translated = translate(ConnectError.from(error), label);
        if (translated instanceof AuthError && attempt === 0) continue;
        throw translated;
      }
    }
  }
}
