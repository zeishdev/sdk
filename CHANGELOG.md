# Changelog

`zeish`, `@zeish/sdk` and `harbor-zeish` share one version number.

## 0.3.0

Python, TypeScript and `zeishctl` now take their defaults, error mapping and retry rules from
one shared definition. Tests fail if an operation or argument exists in only one of the SDKs.

### Changed

- Creating a volume or network, and setting an internet policy with `internet_policies.set` /
  `internetPolicies.set`, is retried after a temporary failure. An idempotency key keeps a
  retry from creating a second one.
- `PROTO_REF` is a hash of the API definitions. SDKs that speak the same API have the same
  value.

### Added

- Python: `PathNotFoundError`, raised when a path to download does not exist. It is a
  `NotFoundError` and still a `FileNotFoundError`.
- Python: `files.read_text`.

## 0.2.1

### Fixed

- Python: a program that ends soon after `files.download` no longer prints a traceback. The
  downloaded files were complete before too.

## 0.2.0

If you upload files or pass `stdin`, update: earlier versions can lose data.

### Fixed

- `files.upload()` sends the whole file or folder. Before, larger uploads failed, or left out
  files without an error.
- `exec.run` and `exec.start` with `stdin`, and `send_input` / `sendInput`, send all of the
  input. Before, a command could get only the first part of anything over 64 KiB.
- Sending input waits while the command is not reading, and fails after five minutes without
  progress.
- Python: a cancelled call ends as cancelled, so `asyncio.wait_for` raises `TimeoutError`
  and not `ZeishError`.

### Changed

- Uploads are much faster. They keep an archive in `/workspace` until it is unpacked, so they
  need twice the space for a short time. Where that is not possible, they are as slow as before.

### Added

- The TypeScript SDK, `@zeish/sdk`.
- Python: interactive terminals, desktops, artifacts, sandbox logs, metrics, events and ports,
  template management, secrets, SSH keys, API keys, networks, volumes, regions, organizations,
  usage, billing, audit logs and support tickets.

## 0.1.0

The first version of `zeish` and `harbor-zeish`.
