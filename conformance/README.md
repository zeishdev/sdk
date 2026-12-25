# Zeish SDK conformance suite

One behavioural spec for every Zeish SDK. Scenarios are data (`scenarios/*.yaml`); each
SDK has a small runner that maps steps onto its own core API. A behaviour change is made
here first, and every SDK's CI fails until it conforms. See `docs/sdk-architecture.md` §3.

Defaults, error kinds, retry rules and the list of operations are in [`../spec`](../spec).

## Targets

| `ZEISH_CONFORMANCE_TARGET` | What runs                                                                                                                      | When                         |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ---------------------------- |
| `fake` (default)           | In-process fake of the control plane and sandboxd. Commands run with the host's `/bin/sh`, so exec and tar semantics are real. | Every PR                     |
| `region`                   | A real dev region. Needs `ZEISH_API_KEY`, `ZEISH_API_URL`, `ZEISH_CONFORMANCE_TEMPLATE`.                                       | Nightly and before a release |

Scenarios marked `target: fake` (fault injection) are skipped on `region`. Steps whose name
starts with `fault.` are no-ops on `region`.

## Scenario format

```yaml
id: exec-run
summary: one line
needs: [sandbox] # the runner creates one sandbox (template ${TEMPLATE}) and destroys it after
target: fake # optional: only on this target
steps:
  - <operation>: { <args> }
    expect: { <assertions> } # optional
```

Variables: `${ROOT}` is a scratch directory with an absolute path (a temp dir in the fake,
`/tmp/zeish-conformance-<random>` in a sandbox); `${TEMPLATE}` is the template id.

### Operations (the core's public surface)

| Step                                                                                            | Core call                                                   |
| ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `sandbox.create: {template \| snapshot}`                                                        | `sandboxes.create(template=…)` / `source=SnapshotSource(…)` |
| `sandbox.refresh`                                                                               | `sandbox.refresh()`                                         |
| `sandbox.snapshot: {name}`                                                                      | `sandbox.snapshot(name)`                                    |
| `sandbox.clone: {as}`                                                                           | `sandbox.clone()`, stored under `as`                        |
| `sandbox.destroy: {sandbox?}`                                                                   | `sandbox.destroy()`                                         |
| `templates.from_image: {image}`                                                                 | `templates.from_image(image)`                               |
| `exec.run: {cmd \| argv, stdin?, env?, cwd?, timeout_ms?}`                                      | `exec.run(…)`                                               |
| `exec.stream: {…same}`                                                                          | `exec.stream(…)` (collect events)                           |
| `exec.start: {cmd, as}` · `exec.wait/attach/send_input/signal: {job, …}`                        | detached execution handle                                   |
| `files.upload: {local_file \| local_tree, remote}`                                              | `files.upload(local, remote)`                               |
| `files.download: {remote}`                                                                      | `files.download(remote, local)`                             |
| `files.write/read/exists/remove: {path, …}`                                                     | workspace API                                               |
| `fault.inject: {rpc, code, times}` · `fault.expire_tokens` · `fault.drop_stream_after_bytes: N` | fake only                                                   |

`local_file` is `{content, mode?}` or `{random_bytes, seed}` (bytes from a seeded PRNG:
`random.Random(seed).randbytes(n)` in Python; other runners must match that byte stream or
read the fixture it produces).

### Assertions

`state`, `exit_code`, `stdout`, `stderr`, `stdout_contains`, `stdout_lines`,
`stdout_last_line`, `not_ok`, `first`/`last` (event kinds), `status`, `content`, `tree`,
`value`, `random_bytes`+`seed`, and `error` (one of `not_found`, `file_not_found`,
`not_supported`, `unavailable`, `invalid_argument`, `auth`).

## Semantics the scenarios pin down

- Exec state is typed (`exited`, `signaled`, `timed_out`, `failed_to_start`); a non-zero
  exit is a result, not an error.
- Output streams are separate and byte-exact. Detached executions resume with `Attach`;
  `Run` streams are not attachable and report `UNAVAILABLE` if the connection drops.
- Transfers work on any absolute path as root and preserve file modes.
- Unary control calls retry `unavailable` only when idempotent. Creates, clones and
  snapshots carry an idempotency key, so they are retried.
- A rejected data-plane token is refreshed once, transparently.
- Destroy is idempotent.
