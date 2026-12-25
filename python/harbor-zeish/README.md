# harbor-zeish

Harbor's `BaseEnvironment` provider backed by the `zeish` Python SDK.

```bash
pip install harbor-zeish   # Python 3.12 or later
```

## Local setup

For a local or development run, set `ZEISH_API_URL` to the Cloud API origin and
`ZEISH_API_KEY` to a key for that environment. Set `ZEISH_TEMPLATE` to an existing
template ID. Until the SDK can create templates from images, use that template
to supply the guest image for the task.

```toml
# task.toml
[environment]
network_mode = "public"
```

Include an `environment/` directory and run with Harbor's provider loader:

```bash
harbor run --path ./task -e harbor_zeish:ZeishEnvironment
```

Harbor's `--environment-kwarg` flag also accepts `template`, `region`, and `ttl`.
Leave `region` unset to use the Cloud API's default. `ZEISH_API_URL` defaults to
`https://api.zei.sh` when omitted.

The adapter requests an ephemeral sandbox, maps Harbor's lifecycle, exec, and
file methods onto `zeish`, and deletes the sandbox during `stop()`.
`stop(delete=False)` leaves the sandbox and client alive because Zeish currently
has no suspend operation. The server destroys the sandbox
when its TTL passes (3600 seconds by default).

Harbor's public network policy is supported. Restricted policies are rejected
before provisioning because the current API applies egress rules after create,
which could let the guest entrypoint run before the restriction takes effect.
Create-time atomic egress support is required before advertising no-network or
allowlist support. GPU, compose, streaming, and mounted Harbor environments are
not advertised as supported.

## Windows tasks

Set `os = "windows"` under `[environment]` in `task.toml` and pass a Windows
template. The two must match: the adapter cannot see which system a template has.
Commands run with `cmd.exe` as `LocalSystem`, and a `user` in the task is ignored.
Windows templates need at least 2 CPUs and 2048 MiB of memory.

The adapter does not contain transport, auth, retry, status, or file-transfer
logic; those remain in `zeish`.
