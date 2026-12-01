# harbor-zeish

Harbor's `BaseEnvironment` provider backed by the `zeish` Python SDK.

## Local setup

Set `ZEISH_API_KEY`, `ZEISH_API_URL` (optional; defaults to `https://api.zei.sh`),
and `ZEISH_TEMPLATE` to an existing template ID in a local or development Zeish
environment. `docker_image` currently requires P1-3's image-to-template API;
until then, choose a template explicitly.

```toml
# task.toml
[environment]
network_mode = "public"

[environment.kwargs]
template = "tmpl_dev_ubuntu"
region = "local"
ttl = 3600
```

Run with Harbor's provider loader:

```bash
harbor run --path ./task -e harbor_zeish:ZeishEnvironment
```

The adapter requests an ephemeral sandbox, maps Harbor's lifecycle, exec, and
file methods onto `zeish`, and deletes the sandbox during `stop()`.
`stop(delete=False)` leaves the sandbox and client alive because Zeish currently
has no suspend operation. TTL is recorded as SDK metadata today; machined-backed
TTL enforcement arrives with P1-2.

Harbor's public network policy is supported. Restricted policies are rejected
before provisioning because the current API applies egress rules after create,
which could let the guest entrypoint run before the restriction takes effect.
Create-time atomic egress support is required before advertising no-network or
allowlist support. GPU, Windows, compose, streaming, and mounted Harbor
environments are not advertised as supported.

The adapter does not contain transport, auth, retry, status, or file-transfer
logic; those remain in `zeish`.
