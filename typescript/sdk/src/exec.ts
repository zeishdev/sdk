/**
 * Process execution over `zeish.sandbox.exec.v1` (sandboxd).
 *
 * `run` collects, `stream` yields events, `start` detaches and returns a handle. A `Run`
 * stream that drops cannot be resumed (sandboxd doesn't persist Run IDs as jobs); detached
 * executions resume through `Attach` from the last byte seen on each stream, so callers
 * see every byte exactly once.
 */
import { create } from '@bufbuild/protobuf';
import {
  AttachRequestSchema,
  CommandSpecSchema,
  ExecutionState,
  GetRequestSchema,
  OpenTerminalRequestSchema,
  TerminalSizeSchema,
  type OpenTerminalRequest,
  ListRequestSchema,
  OutputStream,
  RunRequestSchema,
  Signal,
  SendInputRequestSchema,
  SignalRequestSchema,
  StartRequestSchema,
  WaitRequestSchema,
  type CommandSpec,
  type ExecEvent as ProtoExecEvent,
  type Execution as ProtoExecution,
} from './gen/zeish/sandbox/exec/v1/exec_pb.js';
import type { DataAccess } from './data-access.js';
import { InvalidRequestError, RateLimitedError, UnavailableError, ZeishError } from './errors.js';
import { shellJoin, shellQuote } from './shell.js';

export type ExecState =
  'running' | 'exited' | 'signaled' | 'timed_out' | 'failed_to_start' | 'unknown';
export type StreamName = 'stdout' | 'stderr';
export type Command = string | readonly string[];
export type SignalName = 'term' | 'kill' | 'int' | 'hup' | 'quit';

export type ExecEvent =
  | { kind: 'started'; executionId: string }
  | { kind: 'output'; stream: StreamName; data: Uint8Array; offset: number }
  | { kind: 'exited'; state: ExecState; exitCode: number; signal: number; truncated: boolean };

const STATES: Partial<Record<ExecutionState, ExecState>> = {
  [ExecutionState.RUNNING]: 'running',
  [ExecutionState.EXITED]: 'exited',
  [ExecutionState.SIGNALED]: 'signaled',
  [ExecutionState.TIMED_OUT]: 'timed_out',
  [ExecutionState.FAILED_TO_START]: 'failed_to_start',
};
const STREAMS: Partial<Record<OutputStream, StreamName>> = {
  [OutputStream.STDOUT]: 'stdout',
  [OutputStream.STDERR]: 'stderr',
};
const SIGNALS: Record<SignalName, Signal> = {
  term: Signal.TERM,
  kill: Signal.KILL,
  int: Signal.INT,
  hup: Signal.HUP,
  quit: Signal.QUIT,
};

// A command's stdin is a pipe that usually holds 64 KiB, and the sandbox takes only what fits.
const STDIN_MIN = 64 << 10;
const STDIN_MAX = 1 << 20;
// How long a command may leave its stdin full before sending fails.
const STDIN_STALL_MS = 300_000;
const decoder = new TextDecoder('utf-8');

export class ExecResult {
  constructor(
    readonly exitCode: number,
    readonly state: ExecState,
    readonly stdoutBytes: Uint8Array = new Uint8Array(),
    readonly stderrBytes: Uint8Array = new Uint8Array(),
    readonly signal = 0,
    readonly executionId = '',
    readonly durationMs = 0,
    /** sandboxd stopped framing output (Run caps at 8 MiB); use start()+attach() for more. */
    readonly truncated = false
  ) {}

  get stdout(): string {
    return decoder.decode(this.stdoutBytes);
  }
  get stderr(): string {
    return decoder.decode(this.stderrBytes);
  }
  get ok(): boolean {
    return this.state === 'exited' && this.exitCode === 0;
  }
  /** Throw `ExecError` unless the command exited 0. */
  check(): this {
    if (!this.ok) throw new ExecError(this);
    return this;
  }
}

export class ExecError extends ZeishError {
  constructor(readonly result: ExecResult) {
    const tail = (result.stderr || result.stdout).slice(-2000);
    super(`command ${result.state} (exit ${result.exitCode}): ${tail}`, {
      code: 'failed_precondition',
    });
  }
}

/** Applied to every exec unless overridden per call: `docker exec` semantics. */
export interface ExecDefaults {
  cwd?: string;
  env: Record<string, string>;
  user?: string | number;
}

export interface ExecOptions {
  cwd?: string;
  env?: Record<string, string>;
  /** Kill the command after this long; the result state is `timed_out`. */
  timeoutMs?: number;
  stdin?: Uint8Array | string;
  /** Run as this user. Non-root users wrap the command with `su` (names) or `setpriv` (ids). */
  user?: string | number;
}

export interface RunOptions extends ExecOptions {
  onOutput?: (event: Extract<ExecEvent, { kind: 'output' }>) => void;
}

export interface StartOptions extends ExecOptions {
  label?: string;
}

/**
 * Build a CommandSpec. A string runs via `/bin/sh -c`; an array is exec'd directly.
 * A non-root `user` wraps the command, since sandboxd runs commands as root.
 */
export function commandSpec(
  cmd: Command,
  options: ExecOptions & { label?: string } = {}
): CommandSpec {
  let command = cmd;
  const { user } = options;
  if (user !== undefined && String(user) !== 'root' && String(user) !== '0') {
    const line = typeof cmd === 'string' ? cmd : shellJoin(cmd);
    command =
      typeof user === 'number' || /^\d+$/.test(user)
        ? `setpriv --reuid=${shellQuote(String(user))} --regid=${shellQuote(String(user))} --clear-groups /bin/sh -c ${shellQuote(line)}`
        : `su -s /bin/sh ${shellQuote(user)} -c ${shellQuote(line)}`;
  }
  const stdin =
    typeof options.stdin === 'string' ? new TextEncoder().encode(options.stdin) : options.stdin;
  return create(CommandSpecSchema, {
    workingDir: options.cwd ?? '',
    env: { ...options.env },
    timeoutMs: options.timeoutMs ? Math.trunc(options.timeoutMs) : 0,
    stdin: stdin ?? new Uint8Array(),
    label: options.label ?? '',
    ...(typeof command === 'string' ? { shell: command } : { argv: [...command] }),
  });
}

export function toEvent(ev: ProtoExecEvent): ExecEvent {
  const e = ev.event;
  switch (e.case) {
    case 'started':
      return { kind: 'started', executionId: e.value.executionId };
    case 'output':
      return {
        kind: 'output',
        stream: STREAMS[e.value.stream] ?? 'stdout',
        data: e.value.data,
        offset: Number(e.value.offset),
      };
    case 'exited':
      return {
        kind: 'exited',
        state: STATES[e.value.state] ?? 'unknown',
        exitCode: e.value.exitCode,
        signal: e.value.termSignal,
        truncated: e.value.outputTruncated,
      };
    default:
      throw new UnavailableError(`unexpected exec event ${String(e.case)}`);
  }
}

export function resultFromExecution(x: ProtoExecution): ExecResult {
  const ended = Number(x.endedAtUnixMs);
  return new ExecResult(
    x.exitCode,
    STATES[x.state] ?? 'unknown',
    x.stdoutTail,
    x.stderrTail,
    x.termSignal,
    x.executionId,
    ended ? Math.max(0, ended - Number(x.startedAtUnixMs)) : 0,
    x.stdoutTruncated || x.stderrTruncated
  );
}

/** Drain an event stream into a result. Throws if it ends without an exit event. */
export async function collect(events: AsyncIterable<ExecEvent>): Promise<ExecResult> {
  const out: Uint8Array[] = [];
  const err: Uint8Array[] = [];
  for await (const ev of events) {
    if (ev.kind === 'output') (ev.stream === 'stdout' ? out : err).push(ev.data);
    else if (ev.kind === 'exited') {
      return new ExecResult(
        ev.exitCode,
        ev.state,
        Buffer.concat(out),
        Buffer.concat(err),
        ev.signal,
        '',
        0,
        ev.truncated
      );
    }
  }
  throw new UnavailableError('exec stream ended without an exit event');
}

/** A queue an async generator can drain: the request side of a bidirectional stream. */
class RequestQueue<T> implements AsyncIterable<T> {
  private items: T[] = [];
  private waiting: ((r: IteratorResult<T>) => void) | null = null;
  private closed = false;

  push(item: T): void {
    if (this.closed) return;
    if (this.waiting) {
      const resolve = this.waiting;
      this.waiting = null;
      resolve({ value: item, done: false });
    } else {
      this.items.push(item);
    }
  }

  end(): void {
    this.closed = true;
    this.waiting?.({ value: undefined, done: true });
    this.waiting = null;
  }

  [Symbol.asyncIterator](): AsyncIterator<T> {
    return {
      next: () => {
        if (this.items.length) return Promise.resolve({ value: this.items.shift()!, done: false });
        if (this.closed) return Promise.resolve({ value: undefined, done: true });
        return new Promise(resolve => {
          this.waiting = resolve;
        });
      },
      return: () => {
        this.end();
        return Promise.resolve({ value: undefined, done: true });
      },
      // The transport requires it, and calls it when the stream breaks.
      throw: error => {
        this.end();
        return Promise.reject(error);
      },
    };
  }
}

/**
 * An interactive PTY (`sandbox.exec.terminal`). Iterate for the raw output; `write` sends
 * keystrokes. After the output ends `exitCode` is the process's exit status (`undefined` if
 * the stream closed without one).
 *
 * ```ts
 * const term = sandbox.exec.terminal('bash', { cols: 100, rows: 30 });
 * await term.write('echo hi\nexit\n');
 * for await (const chunk of term) process.stdout.write(chunk);
 * ```
 */
export class Terminal implements AsyncIterable<Uint8Array> {
  exitCode: number | undefined;
  private readonly requests = new RequestQueue<OpenTerminalRequest>();

  constructor(
    private readonly access: DataAccess,
    spec: CommandSpec,
    size: { cols: number; rows: number }
  ) {
    this.requests.push(
      create(OpenTerminalRequestSchema, { payload: { case: 'open', value: spec } })
    );
    if (size.cols || size.rows) this.resize(size.cols, size.rows);
  }

  /** Send keystrokes. */
  async write(data: string | Uint8Array): Promise<void> {
    const stdin = typeof data === 'string' ? new TextEncoder().encode(data) : data;
    this.requests.push(
      create(OpenTerminalRequestSchema, { payload: { case: 'stdin', value: stdin } })
    );
  }

  async resize(cols: number, rows: number): Promise<void> {
    const size = create(TerminalSizeSchema, { cols, rows });
    this.requests.push(
      create(OpenTerminalRequestSchema, { payload: { case: 'resize', value: size } })
    );
  }

  /** End the input side. */
  async close(): Promise<void> {
    this.requests.end();
  }

  async *[Symbol.asyncIterator](): AsyncGenerator<Uint8Array> {
    const stream = this.access.bidiStream('exec.open_terminal', (plane, o) =>
      plane.exec.openTerminal(this.requests, o)
    );
    try {
      for await (const resp of stream) {
        if (resp.payload.case === 'data') yield resp.payload.value;
        else if (resp.payload.case === 'exited') {
          this.exitCode = resp.payload.value.exitCode;
          return;
        }
      }
    } finally {
      this.requests.end();
    }
  }
}

export class Exec {
  constructor(
    private readonly access: DataAccess,
    readonly defaults: ExecDefaults
  ) {}

  private spec(cmd: Command, o: ExecOptions & { label?: string }): CommandSpec {
    const d = this.defaults;
    const user = o.user ?? d.user;
    if (user !== undefined) {
      this.access.requireLinux('running a command as another user is');
    }
    return commandSpec(cmd, {
      ...o,
      cwd: o.cwd ?? d.cwd,
      env: { ...d.env, ...o.env },
      user,
    });
  }

  /**
   * Open an interactive PTY running `cmd` (default: a shell). A zero `cols`/`rows` leaves
   * the size to the server.
   */
  terminal(cmd?: Command, options: ExecOptions & { cols?: number; rows?: number } = {}): Terminal {
    const { cols = 0, rows = 0, ...rest } = options;
    // Without a command, the sandbox starts the shell of its own system.
    const command = cmd ?? (this.access.isLinux ? '/bin/sh' : []);
    return new Terminal(this.access, this.spec(command, rest), { cols, rows });
  }

  /** Run to completion and collect output. Never throws on a non-zero exit. */
  async run(cmd: Command, options: RunOptions = {}): Promise<ExecResult> {
    const t0 = Date.now();
    const out: Uint8Array[] = [];
    const err: Uint8Array[] = [];
    let executionId = '';
    for await (const ev of this.stream(cmd, options)) {
      if (ev.kind === 'started') executionId = ev.executionId;
      else if (ev.kind === 'output') {
        (ev.stream === 'stdout' ? out : err).push(ev.data);
        options.onOutput?.(ev);
      } else {
        return new ExecResult(
          ev.exitCode,
          ev.state,
          Buffer.concat(out),
          Buffer.concat(err),
          ev.signal,
          executionId,
          Date.now() - t0,
          ev.truncated
        );
      }
    }
    throw new UnavailableError('exec stream ended without an exit event');
  }

  /** Yield `started`, then `output` chunks, then one `exited`. */
  async *stream(cmd: Command, options: ExecOptions = {}): AsyncGenerator<ExecEvent> {
    if (options.stdin !== undefined) {
      // Run takes no inline stdin: start detached, feed stdin, then attach.
      const execution = await this.start(cmd, options);
      yield { kind: 'started', executionId: execution.id };
      yield* execution.attach();
      return;
    }
    const spec = this.spec(cmd, options);
    try {
      for await (const resp of this.access.serverStream('exec.run', (plane, o) =>
        plane.exec.run(create(RunRequestSchema, { spec }), o)
      )) {
        const ev = toEvent(resp.event!);
        yield ev;
        if (ev.kind === 'exited') return;
      }
    } catch (error) {
      if (error instanceof UnavailableError) {
        throw new UnavailableError(
          'Run stream dropped; Run executions cannot be resumed. Use exec.start() for attachable commands.',
          { cause: error }
        );
      }
      throw error;
    }
    throw new UnavailableError(
      'Run stream ended without an exit event; Run executions cannot be resumed. ' +
        'Use exec.start() for attachable commands.'
    );
  }

  /** Start detached. The process keeps running (and its output retained) without us. */
  async start(cmd: Command, options: StartOptions = {}): Promise<Execution> {
    const { stdin, ...rest } = options;
    const spec = this.spec(cmd, rest);
    const resp = await this.access.unary(
      'exec.start',
      (plane, o) => plane.exec.start(create(StartRequestSchema, { spec }), o),
      { idempotent: false }
    );
    const execution = new Execution(this.access, resp.execution!.executionId);
    if (stdin !== undefined) {
      try {
        await execution.sendInput(stdin, { close: true });
      } catch (error) {
        // Like a shell pipe: a command may end, or close its stdin, without reading everything.
        // While it ends, the sandbox may say "unavailable".
        if (!(error instanceof InvalidRequestError || error instanceof UnavailableError)) {
          throw error;
        }
        const closed = error.code === 'failed_precondition';
        if (!closed && (await execution.status()).state === 'running') throw error;
      }
    }
    return execution;
  }

  async list(options: { runningOnly?: boolean; label?: string } = {}): Promise<ExecResult[]> {
    const resp = await this.access.unary(
      'exec.list',
      (plane, o) =>
        plane.exec.list(
          create(ListRequestSchema, {
            runningOnly: options.runningOnly ?? false,
            label: options.label ?? '',
          }),
          o
        ),
      { idempotent: true }
    );
    return resp.executions.map(resultFromExecution);
  }
}

/** Handle to a detached execution. */
export class Execution {
  private lastInput: Promise<unknown> = Promise.resolve();

  constructor(
    private readonly access: DataAccess,
    readonly id: string
  ) {}

  async status(): Promise<ExecResult> {
    const resp = await this.access.unary(
      'exec.get',
      (plane, o) => plane.exec.get(create(GetRequestSchema, { executionId: this.id }), o),
      { idempotent: true }
    );
    return resultFromExecution(resp.execution!);
  }

  /**
   * Wait for exit; returns the still-running state if `timeoutMs` elapses. Output in the
   * result is the retained tail; use `attach()` for all of it.
   */
  async wait(options: { timeoutMs?: number } = {}): Promise<ExecResult> {
    const deadline = options.timeoutMs === undefined ? undefined : Date.now() + options.timeoutMs;
    for (;;) {
      // Bounded server-side waits keep idle proxies from cutting the request.
      const stepMs =
        deadline === undefined ? 30_000 : Math.max(0, Math.min(30_000, deadline - Date.now()));
      const resp = await this.access.unary(
        'exec.wait',
        (plane, o) =>
          plane.exec.wait(
            create(WaitRequestSchema, {
              executionId: this.id,
              deadlineMs: Math.max(1, Math.trunc(stepMs)),
            }),
            o
          ),
        { idempotent: true, rpcTimeoutMs: stepMs + 30_000 }
      );
      const result = resultFromExecution(resp.execution!);
      if (result.state !== 'running' || (deadline !== undefined && Date.now() >= deadline))
        return result;
    }
  }

  /** Stream output from `fromOffset` (per stream) through exit. */
  attach(fromOffset = 0): AsyncGenerator<ExecEvent> {
    return attachEvents(this.access, this.id, { stdout: fromOffset, stderr: fromOffset });
  }

  /**
   * Send all of `data` to the command, and wait while it is not reading. Returns the bytes
   * its stdin has taken so far. Throws if the command takes nothing
   * for five minutes, or ends before it has everything.
   */
  sendInput(data: Uint8Array | string, options: { close?: boolean } = {}): Promise<number> {
    const bytes = typeof data === 'string' ? new TextEncoder().encode(data) : data;
    // One at a time, so the pieces of two calls do not mix.
    const sent = this.lastInput.then(() => this.sendAll(bytes, options.close ?? false));
    this.lastInput = sent.catch(() => undefined);
    return sent;
  }

  private async sendAll(data: Uint8Array, close: boolean): Promise<number> {
    if (!data.length) return this.sendPiece(data, close);
    const start = await this.sendPiece(new Uint8Array(), false);
    let total = start;
    let size = STDIN_MIN;
    let pauseMs = 10;
    let progress = Date.now();
    while (total - start < data.length) {
      const sent = total - start;
      const piece = data.subarray(sent, sent + size);
      let now = total;
      try {
        now = await this.sendPiece(piece, close && sent + piece.length === data.length);
      } catch (error) {
        if (error instanceof ZeishError && error.code === 'aborted') {
          // Only a part was written before the sandbox stopped waiting.
          now = await this.sendPiece(new Uint8Array(), false);
        } else if (!(error instanceof RateLimitedError)) throw error; // The pipe is full.
      }
      if (now < total || now > total + piece.length) {
        throw new ZeishError(
          `stdin took ${now - total} bytes of ${piece.length}; ` +
            'is something else writing to this command?'
        );
      }
      if (now > total) {
        // Sending again what did not fit is wasted, so follow what is taken.
        size = now - total === size ? Math.min(size * 2, STDIN_MAX) : STDIN_MIN;
        total = now;
        pauseMs = 10;
        progress = Date.now();
        continue;
      }
      if (Date.now() - progress > STDIN_STALL_MS) {
        throw new UnavailableError(
          `the command stopped reading its stdin after ${sent} of ${data.length} bytes`
        );
      }
      await new Promise(done => setTimeout(done, pauseMs));
      pauseMs = Math.min(pauseMs * 2, 500);
    }
    return total;
  }

  private async sendPiece(data: Uint8Array, closeStdin: boolean): Promise<number> {
    const resp = await this.access.unary(
      'exec.send_input',
      (plane, o) =>
        plane.exec.sendInput(
          create(SendInputRequestSchema, {
            executionId: this.id,
            data,
            closeStdin,
          }),
          o
        ),
      { idempotent: false }
    );
    return Number(resp.stdinBytes);
  }

  async closeStdin(): Promise<void> {
    await this.sendInput(new Uint8Array(), { close: true });
  }

  async signal(signal: SignalName = 'term'): Promise<ExecResult> {
    const resp = await this.access.unary(
      'exec.signal',
      (plane, o) =>
        plane.exec.signal(
          create(SignalRequestSchema, { executionId: this.id, signal: SIGNALS[signal] }),
          o
        ),
      { idempotent: true }
    );
    return resultFromExecution(resp.execution!);
  }

  kill(): Promise<ExecResult> {
    return this.signal('kill');
  }
}

/** Attach and yield only bytes past `seen` on each stream (Attach takes one offset). */
export async function* attachEvents(
  access: DataAccess,
  executionId: string,
  seen: Record<StreamName, number>
): AsyncGenerator<ExecEvent> {
  const fromOffset = BigInt(Math.min(seen.stdout, seen.stderr));
  const stream = access.serverStream('exec.attach', (plane, o) =>
    plane.exec.attach(create(AttachRequestSchema, { executionId, fromOffset }), o)
  );
  for await (const resp of stream) {
    let ev = toEvent(resp.event!);
    if (ev.kind === 'started') continue;
    if (ev.kind === 'output') {
      const have = seen[ev.stream];
      const end = ev.offset + ev.data.length;
      if (ev.offset > have) {
        throw new UnavailableError(
          'Attach output starts beyond the requested offset; the missing prefix ' +
            "has expired from the server's output journal"
        );
      }
      if (end <= have) continue;
      if (ev.offset < have) ev = { ...ev, data: ev.data.subarray(have - ev.offset), offset: have };
      seen[ev.stream] = end;
    }
    yield ev;
    if (ev.kind === 'exited') return;
  }
  throw new UnavailableError(`attach to ${executionId} ended without an exit event`);
}
