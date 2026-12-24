/**
 * Exercises the real transports (Connect over HTTP/1.1 for the control plane, gRPC over
 * h2c for the data plane) against in-process connect-node servers, so header handling,
 * server streaming and client streaming are covered beyond the fake backend.
 */
import { create } from '@bufbuild/protobuf';
import { Code, ConnectError, type ConnectRouter } from '@connectrpc/connect';
import { connectNodeAdapter } from '@connectrpc/connect-node';
import { randomBytes } from 'node:crypto';
import { createServer as createHttp1 } from 'node:http';
import { createServer as createHttp2, type ServerHttp2Session } from 'node:http2';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, expect, test } from 'vitest';
import {
  GetSandboxAccessResponseSchema,
  GetSandboxResponseSchema,
  SandboxControlService,
  SandboxSchema,
  SandboxState,
} from '../src/gen/zeish/sandbox/control/v1/control_pb.js';
import {
  SandboxDataService,
  FileMetadataSchema,
  ReadFileStreamResponseSchema,
  WriteFileStreamResponseSchema,
} from '../src/gen/zeish/sandbox/data/v1/data_pb.js';
import {
  ExecEventSchema,
  ExecService,
  ExecutionState,
  OpenTerminalResponseSchema,
  OutputStream,
  RunResponseSchema,
} from '../src/gen/zeish/sandbox/exec/v1/exec_pb.js';
import { NotFoundError, Zeish } from '../src/index.js';

const seen: { apiKey?: string; client?: string; bearer?: string } = {};
let control: ReturnType<typeof createHttp1>;
let plane: ReturnType<typeof createHttp2>;
const planeSessions: ServerHttp2Session[] = [];
let client: Zeish;
const written: Buffer[] = [];

const listen = (server: {
  listen(port: number, host: string, cb: () => void): unknown;
  address(): unknown;
}) =>
  new Promise<number>(resolve =>
    server.listen(0, '127.0.0.1', () => resolve((server.address() as AddressInfo).port))
  );

beforeAll(async () => {
  plane = createHttp2(
    connectNodeAdapter({
      grpc: true,
      connect: false,
      grpcWeb: false,
      routes: (router: ConnectRouter) => {
        router.service(ExecService, {
          async *run(req, ctx) {
            seen.bearer = ctx.requestHeader.get('authorization') ?? undefined;
            yield create(RunResponseSchema, {
              event: create(ExecEventSchema, {
                event: { case: 'started', value: { executionId: 'x1' } },
              }),
            });
            yield create(RunResponseSchema, {
              event: create(ExecEventSchema, {
                event: {
                  case: 'output',
                  value: {
                    stream: OutputStream.STDOUT,
                    data: Buffer.from(req.spec?.shell ?? ''),
                    offset: 0n,
                  },
                },
              }),
            });
            yield create(RunResponseSchema, {
              event: create(ExecEventSchema, {
                event: { case: 'exited', value: { state: ExecutionState.EXITED, exitCode: 0 } },
              }),
            });
          },
          async *openTerminal(requests) {
            for await (const { payload } of requests) {
              if (payload.case === 'open' && payload.value.shell === 'missing')
                throw new ConnectError('no such program', Code.Internal);
              if (payload.case !== 'stdin') continue;
              yield create(OpenTerminalResponseSchema, {
                payload: { case: 'data', value: payload.value },
              });
              yield create(OpenTerminalResponseSchema, {
                payload: { case: 'exited', value: { exitCode: 3 } },
              });
              return;
            }
          },
        });
        router.service(SandboxDataService, {
          async *readFileStream() {
            const data = randomBytes(1 << 20); // zeros would get very small by compression
            for (;;) yield create(ReadFileStreamResponseSchema, { data });
          },
          async writeFileStream(requests) {
            for await (const r of requests) written.push(Buffer.from(r.data));
            return create(WriteFileStreamResponseSchema, {
              metadata: create(FileMetadataSchema, {
                path: 'f.txt',
                sizeBytes: BigInt(written.reduce((n, b) => n + b.length, 0)),
              }),
            });
          },
        });
      },
    })
  );
  plane.on('session', session => planeSessions.push(session));
  const planePort = await listen(plane);

  control = createHttp1(
    connectNodeAdapter({
      requestPathPrefix: '/rpc',
      routes: (router: ConnectRouter) => {
        router.service(SandboxControlService, {
          getSandbox(req, ctx) {
            seen.apiKey = ctx.requestHeader.get('x-api-key') ?? undefined;
            seen.client = ctx.requestHeader.get('x-zeish-client') ?? undefined;
            if (req.id === 'missing') throw new ConnectError('no such sandbox', Code.NotFound);
            return create(GetSandboxResponseSchema, {
              sandbox: create(SandboxSchema, { id: req.id, status: SandboxState.RUNNING }),
            });
          },
          getSandboxAccess() {
            return create(GetSandboxAccessResponseSchema, {
              sandboxRpcUrl: `http://127.0.0.1:${planePort}`,
              token: 'tok',
              expiresAt: new Date(Date.now() + 600_000).toISOString(),
            });
          },
        });
      },
    })
  );
  const controlPort = await listen(control);
  client = new Zeish({
    apiKey: 'k-123',
    apiUrl: `http://127.0.0.1:${controlPort}`,
    retry: { attempts: 1 },
  });
});

afterAll(async () => {
  await client.close();
  control.close();
  plane.close();
});

test('control plane: Connect over HTTP/1.1 with auth headers; errors are translated', async () => {
  const sb = await client.sandboxes.get('sbx-1');
  expect(sb.info.status).toBe('running');
  expect(seen.apiKey).toBe('k-123');
  expect(seen.client).toMatch(/^typescript\//);
  await expect(client.sandboxes.get('missing')).rejects.toBeInstanceOf(NotFoundError);
});

test('data plane: gRPC server stream and client stream over h2c', async () => {
  const sb = await client.sandboxes.get('sbx-1');
  const result = await sb.exec.run('echo hello');
  expect(result.stdout).toBe('echo hello');
  expect(result.ok).toBe(true);
  expect(seen.bearer).toBe('Bearer tok');

  const big = Buffer.alloc((1 << 20) + 10, 7);
  const info = await sb.files.write('f.txt', big);
  expect(written.length).toBe(2);
  expect(Buffer.concat(written).equals(big)).toBe(true);
  expect(info.size).toBe(big.length);
});

test('data plane: a terminal is a gRPC stream in both directions', async () => {
  const sb = await client.sandboxes.get('sbx-1');
  const read = async (cmd: string) => {
    const term = sb.exec.terminal(cmd);
    await term.write('hi');
    const chunks: Uint8Array[] = [];
    for await (const chunk of term) chunks.push(chunk);
    return [Buffer.concat(chunks).toString(), term.exitCode];
  };
  expect(await read('bash')).toEqual(['hi', 3]);
  await expect(read('missing')).rejects.toThrow('no such program');
});

test('data plane: the sandbox can send much without waiting for the client', async () => {
  const sb = await client.sandboxes.get('sbx-1');
  // Later calls use the same connection.
  for (let i = 0; i < 3; i++) await sb.exec.run('echo hello');
  const [session, ...more] = planeSessions;
  expect(more).toEqual([]);
  expect(session!.remoteSettings.initialWindowSize).toBe(2 << 20);
  // What is left of the window of the whole connection.
  expect(session!.state.remoteWindowSize).toBeGreaterThan(1 << 20);
});

test('data plane: downloads that nobody reads slow down, and do not block other calls', async () => {
  const sb = await client.sandboxes.get('sbx-1');
  // Together more than the 10 MB at which Node would stop reading the connection.
  const before = planeSessions[0]!.socket.bytesWritten;
  const downloads = Array.from({ length: 8 }, () => sb.files.readStream('endless'));
  try {
    for (const download of downloads) await download.next();
    // Time for the sandbox to fill the windows.
    await new Promise(resolve => setTimeout(resolve, 500));
    expect((await sb.exec.run('echo hello')).stdout).toBe('echo hello');
    // On the wire: the fake sandbox keeps in memory what it may not send yet.
    expect(planeSessions[0]!.socket.bytesWritten - before).toBeLessThan(8 * (8 << 20));
  } finally {
    for (const download of downloads) await download.return(undefined);
  }
});
