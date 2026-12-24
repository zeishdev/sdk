# Getting started (TypeScript)

## Requirements

- Node.js 20 or later.
- A Zeish API key.
- The ID of a template. A template is the image and size a sandbox starts from.

## Install

`@zeish/sdk` is not on npm yet. Build it from this repository and install it from the
checkout:

```bash
git clone https://github.com/zeishdev/sdk
cd sdk/typescript/sdk && npm ci && npm run build
cd /path/to/your/project && npm install /path/to/sdk/typescript/sdk
```

The package is ESM only and ships its own types.

## Create a sandbox

```bash
export ZEISH_API_KEY=...
```

```ts
import { Zeish } from "@zeish/sdk";

await using zeish = new Zeish();
await using sandbox = await zeish.sandboxes.create({ template: "<template id>" });

const result = await sandbox.exec.run("node --version");
console.log(result.stdout);
```

`await using` deletes the sandbox and closes the client when the scope ends. If your
TypeScript target does not support it, call `await sandbox.destroy()` and
`await zeish.close()` in a `finally` block.

`create()` returns once the sandbox is running and can execute a command. If that takes
longer than `readyTimeoutMs` (300000 by default), the SDK deletes the sandbox and throws
`ReadyTimeoutError`.

## Templates

```ts
for (const template of await zeish.templates.list()) {
  console.log(template.id, template.name, template.cpu, template.memoryMb);
}
```

Creating a template from a container image is not available through the SDK yet.

## Next

[Running commands](running-commands.md)
