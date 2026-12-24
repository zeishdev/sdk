# Configuration and errors (TypeScript)

## Credentials

Pass `apiKey` (or `bearerToken`) to the client, or let it look in this order:

1. `ZEISH_API_KEY`
2. `~/.config/zeish.env` (`ZEISH_API_KEY=...` or `API_KEY=...`)
3. `ZEISH_ACCESS_TOKEN`, a session token

## Settings

| Option             | Environment variable                 | Default                                 |
| ------------------ | ------------------------------------ | --------------------------------------- |
| `apiUrl`           | `ZEISH_API_URL`                      | `https://api.zei.sh`                    |
| `readyTimeoutMs`   |                                      | 300000                                  |
| `requestTimeoutMs` |                                      | 60000                                   |
| `retry`            |                                      | 4 attempts, 200 to 5000 ms backoff      |
| `sandboxRpcCa`     | `ZEISH_SANDBOX_RPC_CA` (a file path) | system roots                            |

```ts
const zeish = new Zeish({ requestTimeoutMs: 30_000, retry: { attempts: 2 } });
```

Only calls that are safe to repeat are retried.

## Errors

Every error derives from `ZeishError` and has `code` and `message`.

| Error                 | Meaning                                                  |
| --------------------- | -------------------------------------------------------- |
| `AuthError`           | Missing, invalid or insufficient credentials             |
| `NotFoundError`       | The sandbox, snapshot, template or path does not exist   |
| `PathNotFoundError`   | A remote path in `download` does not exist (a `NotFoundError`) |
| `InvalidRequestError` | Bad arguments, or the resource is in the wrong state     |
| `RateLimitedError`    | A rate, concurrency or quota limit was reached           |
| `UnavailableError`    | A temporary failure that outlasted the retries           |
| `NotSupportedError`   | The feature is not available yet                         |
| `ReadyTimeoutError`   | The sandbox did not become usable in time                |
| `ExecError`           | Thrown by `result.check()` for a failed command          |
