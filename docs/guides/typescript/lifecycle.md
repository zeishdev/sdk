# Sandbox lifecycle (TypeScript)

## Deleting sandboxes

A sandbox keeps running until it is deleted. Use `await using`, or call `destroy()`.
Deleting a sandbox that is already gone is not an error.

```ts
const sandbox = await zeish.sandboxes.create({ template: "<template id>" });
try {
  // ...
} finally {
  await sandbox.destroy();
}
```

An ephemeral sandbox has a hard lifetime that the server enforces, even if your process
is killed. The client also deletes it when `zeish.close()` runs. It cannot use persistent
volumes, and cannot be updated.

```ts
const sandbox = await zeish.sandboxes.create({
  template: "<template id>",
  ephemeral: true,
  ttl: 600,
});
```

`ttl` is in seconds, defaults to 3600 and is at most 86400.

## Find existing sandboxes

```ts
for (const info of await zeish.sandboxes.list()) {
  console.log(info.id, info.name, info.status);
}

const sandbox = await zeish.sandboxes.get("<sandbox id>", { wait: true });
```

## Stop, start, pause and resume

```ts
await sandbox.stop();
await sandbox.start();
await sandbox.pause();
await sandbox.resume();
```

Call `await sandbox.waitReady()` before running commands again.

## Snapshots and clones

```ts
const snapshot = await sandbox.snapshot("after-setup");
console.log(snapshot.id, snapshot.status);

const twin = await sandbox.clone(); // a copy of memory and disk
```

Start a new sandbox from a snapshot:

```ts
import { SnapshotSource } from "@zeish/sdk";

const copy = await zeish.sandboxes.create({ source: new SnapshotSource(snapshot.id) });
```

## Several sandboxes

```ts
const sandboxes = await zeish.sandboxes.createMany(4, { template: "<template id>" });
```

This is one request: either all are created or none are, and if one fails to become ready
the SDK deletes them all. Delete each one when you are done.

At the organization's concurrency limit, a create fails with `RateLimitedError`. Pass
`allowQueue: true` to wait in the queue instead.

## Internet access

```ts
import { InternetPolicy } from "@zeish/sdk";

await sandbox.setInternetPolicy(InternetPolicy.allowOnly(["pypi.org"]));
await sandbox.setInternetPolicy(InternetPolicy.denyAll());
await sandbox.setInternetPolicy(null); // inherit the template or organization rule
```

Hostnames must be exact: no wildcards or IP addresses. The policy applies after the
sandbox is created; passing `internet` to `create()` throws `NotSupportedError`.

## Next

[Configuration and errors](configuration.md)
