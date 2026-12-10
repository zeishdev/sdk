# Sandbox lifecycle

## Deleting sandboxes

A sandbox keeps running until it is deleted. Use it as a context manager, or call
`destroy()`. Deleting a sandbox that is already gone is not an error.

```python
sandbox = await z.sandboxes.create(template="<template id>")
try:
    ...
finally:
    await sandbox.destroy()
```

An ephemeral sandbox has a hard lifetime that the server enforces, even if your
process is killed. The client also deletes it when the client closes. It cannot
use persistent volumes, and cannot be updated.

```python
sandbox = await z.sandboxes.create(template="<template id>", ephemeral=True, ttl=600)
```

`ttl` is in seconds, defaults to 3600 and is at most 86400.

## Find existing sandboxes

```python
for info in await z.sandboxes.list():
    print(info.id, info.name, info.status)

sandbox = await z.sandboxes.get("<sandbox id>", wait=True)
```

## Stop, start, pause and resume

```python
await sandbox.stop()
await sandbox.start()
await sandbox.pause()
await sandbox.resume()
```

Call `await sandbox.wait_ready()` before running commands again.

## Snapshots and clones

```python
snapshot = await sandbox.snapshot("after-setup")
print(snapshot.id, snapshot.status)

twin = await sandbox.clone()  # a copy of memory and disk
```

Start a new sandbox from a snapshot:

```python
copy = await z.sandboxes.create(source=zeish.SnapshotSource(snapshot.id))
```

## Several sandboxes

```python
sandboxes = await z.sandboxes.create_many(4, template="<template id>")
```

This is one request: either all are created or none are, and if one fails to
become ready the SDK deletes them all. Delete each one when you are done.

At the organization's concurrency limit, a create fails with `RateLimitedError`.
Pass `allow_queue=True` to wait in the queue instead.

## Internet access

```python
await sandbox.set_internet_policy(zeish.InternetPolicy.allow_only(["pypi.org"]))
await sandbox.set_internet_policy(zeish.InternetPolicy.deny_all())
await sandbox.set_internet_policy(None)  # inherit the template or organization rule
```

Hostnames must be exact: no wildcards or IP addresses. The policy applies after
the sandbox is created; `create(internet=...)` is not supported.

## Next

[Configuration and errors](configuration.md)
