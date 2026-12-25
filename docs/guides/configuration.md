# Configuration and errors

## Credentials

Pass `api_key=` to the client, or let it look in this order:

1. `ZEISH_API_KEY`
2. `~/.config/zeish.env` (`ZEISH_API_KEY=...` or `API_KEY=...`)
3. `ZEISH_ACCESS_TOKEN`, a session token

## Settings

| Argument | Environment variable | Default |
| --- | --- | --- |
| `api_url` | `ZEISH_API_URL` | `https://api.zei.sh` |
| `ready_timeout` | | 300 seconds |
| `request_timeout` | | 60 seconds |
| `retry` | | 4 attempts, 0.2 to 5 seconds backoff |
| `sandbox_rpc_ca` | `ZEISH_SANDBOX_RPC_CA` (a file path) | system roots |

```python
z = zeish.AsyncZeish(request_timeout=30, retry=zeish.RetryPolicy(attempts=2))
```

Only calls that are safe to repeat are retried.

## Errors

Every exception derives from `zeish.ZeishError` and has `code` and `message`.

| Exception | Meaning |
| --- | --- |
| `AuthError` | Missing, invalid or insufficient credentials |
| `NotFoundError` | The sandbox, snapshot, template or path does not exist |
| `PathNotFoundError` | The path to download does not exist; also a `FileNotFoundError` |
| `InvalidRequestError` | Bad arguments, or the resource is in the wrong state |
| `RateLimitedError` | A rate, concurrency or quota limit was reached |
| `UnavailableError` | A temporary failure that outlasted the retries |
| `NotSupportedError` | The feature is not available yet |
| `ReadyTimeoutError` | The sandbox did not become usable in time |
| `ExecError` | Raised by `result.check()` for a failed command |
