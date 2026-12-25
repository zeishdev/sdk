# @zeish/sdk

TypeScript SDK for [Zeish](https://zei.sh) microVM sandboxes. Async, Node 20 or later.
It has the same behaviour as the Python SDK (`zeish`): both pass the shared
[conformance suite](https://github.com/zeishdev/sdk/tree/main/conformance).

```bash
npm install @zeish/sdk
```

```ts
import { Zeish } from '@zeish/sdk';

await using zeish = new Zeish(); // reads ZEISH_API_KEY
await using sandbox = await zeish.sandboxes.create({ template: '<template id>' });

const result = await sandbox.exec.run('uname -a');
console.log(result.stdout);
```

`await using` deletes the sandbox when the scope ends. Without it, call `sandbox.destroy()`
and `zeish.close()`.

Guides: [getting started](https://github.com/zeishdev/sdk/blob/main/docs/guides/typescript/getting-started.md),
[running commands](https://github.com/zeishdev/sdk/blob/main/docs/guides/typescript/running-commands.md),
[files](https://github.com/zeishdev/sdk/blob/main/docs/guides/typescript/files.md),
[sandbox lifecycle](https://github.com/zeishdev/sdk/blob/main/docs/guides/typescript/lifecycle.md) and
[configuration and errors](https://github.com/zeishdev/sdk/blob/main/docs/guides/typescript/configuration.md).

## What's in it

| API                                                          | What it does                                                     |
| ------------------------------------------------------------ | ---------------------------------------------------------------- |
| `zeish.sandboxes.create / createMany / get / list`           | Lifecycle; `create` waits until the sandbox runs commands        |
| `sandbox.exec.run / stream / start / list`                   | Collect output, iterate events, or start a detached execution    |
| `execution.wait / attach / sendInput / signal / kill`        | Handle to a detached execution; `attach` resumes from any offset |
| `sandbox.files.read / write / list / stat / mkdir / remove`  | Workspace API (paths relative to `/workspace`)                   |
| `sandbox.files.upload / download`                            | Files or directories to or from any absolute path, as root       |
| `sandbox.snapshot / clone / stop / start / pause / resume`   | Snapshots and lifecycle                                          |
| `sandbox.setInternetPolicy(InternetPolicy.allowOnly([...]))` | Egress rules                                                     |
| `zeish.templates.get / list`                                 | Templates                                                        |

```ts
for await (const event of sandbox.exec.stream('make test')) {
  if (event.kind === 'output') process.stdout.write(event.data);
}

const job = await sandbox.exec.start('server.js');
await job.sendInput('hello\n');
const done = await job.wait({ timeoutMs: 60_000 });

await sandbox.files.upload('./task', '/opt/task');
await sandbox.files.download('/logs', './logs');
```

## Differences from the Python SDK

- Names are camelCase and timeouts are milliseconds (`timeoutMs`, `readyTimeoutMs`).
- Async only: there is no synchronous client.
- Events are plain objects with a `kind` of `started`, `output` or `exited`.
- Errors are the same classes. A non-zero exit is a result (`result.ok`, `result.check()`),
  not an error. `PathNotFoundError` is raised for a missing remote path in `download`.

## Configuration

Credentials come from `apiKey` / `bearerToken`, then `ZEISH_API_KEY`,
`~/.config/zeish.env`, then `ZEISH_ACCESS_TOKEN`. `apiUrl` or `ZEISH_API_URL` selects the
API (default `https://api.zei.sh`). `sandboxRpcCa` (or `ZEISH_SANDBOX_RPC_CA`) trusts a
private CA for dev fleets. Unary calls retry transient failures (`retry` option); mutations
carry an idempotency key, so retries are safe.

## Development

```bash
npm ci
npm run typecheck && npm test
./generate.sh          # regenerate src/gen from the vendored protos (needs buf)
```

`src/gen` is generated and committed. Tests run against an in-process fake of the control
plane and sandboxd (`tests/fake-backend.ts`), which runs commands with the host's `/bin/sh`.
`tests/wire.test.ts` also exercises the real Connect and gRPC transports. Run the
conformance suite against a real dev region with `ZEISH_CONFORMANCE_TARGET=region`,
`ZEISH_API_KEY`, `ZEISH_API_URL` and `ZEISH_CONFORMANCE_TEMPLATE`.
