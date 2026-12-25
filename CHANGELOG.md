# Changelog

`zeish`, `@zeish/sdk` and `harbor-zeish` share one version number.

## 0.4.0

### Added

- `files.upload` and `files.download` take any path on Windows. Before, they stayed in
  `C:\workspace`.
- `harbor-zeish` runs tasks with `os = "windows"`.
- Guides for commands on Windows and for agents that use the desktop.

### Changed

- Creating a sandbox and `wait_ready` / `waitReady` return sooner. The server answers as soon
  as the sandbox runs, and the SDK no longer runs a command of its own to test it. A sandbox is
  ready when its agent answers.
- `sandbox.update` keeps the machine. A new template, cpu, memory or network needs a new
  machine, which loses everything outside attached volumes, so it is refused unless
  `allow_machine_replacement` / `allowMachineReplacement` is set.
- `sync_ssh_keys` / `syncSshKeys` adds the keys to the running sandbox instead of replacing its
  machine. It removes only keys that were deleted from an account in the organization.

### Fixed

- `wait_ready` / `waitReady` fails at once, with the reason, when a stopped sandbox could not
  start again. Before, it waited until its timeout.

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
