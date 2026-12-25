# Zeish SDKs

SDKs for [Zeish](https://zei.sh) microVM sandboxes.

| Package           | What it is                                                                | Path                                         |
| ----------------- | ------------------------------------------------------------------------- | -------------------------------------------- |
| `zeish`           | Python SDK, async and sync                                                | [`python/zeish`](python/zeish)               |
| `@zeish/sdk`      | TypeScript SDK (Node 20 or later), async                                  | [`typescript/sdk`](typescript/sdk)           |
| `harbor-zeish`    | [Harbor](https://github.com/harbor-framework/harbor) environment provider | [`python/harbor-zeish`](python/harbor-zeish) |
| Shared base       | API, defaults, errors and retry rules every client is generated from      | [`spec`](spec)                               |
| Conformance suite | Behaviour every Zeish SDK must share                                      | [`conformance`](conformance)                 |

## Install

```bash
pip install zeish          # Python 3.10 or later
npm install @zeish/sdk     # Node 20 or later
pip install harbor-zeish   # Harbor provider, Python 3.12 or later
```

The [changelog](CHANGELOG.md) lists what changed in each version.

## Quickstart

Create an API key and a template in the Zeish dashboard, then:

```bash
export ZEISH_API_KEY=...
```

```python
import zeish

with zeish.Zeish() as z:
    with z.sandboxes.create(template="<template id>") as sandbox:
        print(sandbox.exec.run("uname -a").stdout)
```

Leaving the inner `with` block deletes the sandbox.

The same in TypeScript:

```ts
import { Zeish } from '@zeish/sdk';

await using zeish = new Zeish(); // reads ZEISH_API_KEY
await using sandbox = await zeish.sandboxes.create({ template: '<template id>' });
console.log((await sandbox.exec.run('uname -a')).stdout);
```

Leaving the scope deletes the sandbox.

## Guides

1. [Getting started](docs/guides/getting-started.md)
2. [Running commands](docs/guides/running-commands.md)
3. [Files](docs/guides/files.md)
4. [Sandbox lifecycle](docs/guides/lifecycle.md)
5. [Desktop](docs/guides/desktop.md)
6. [Configuration and errors](docs/guides/configuration.md)

The same guides for TypeScript are in
[`docs/guides/typescript`](docs/guides/typescript/getting-started.md). Runnable Python
programs are in [`python/examples`](python/examples).

## Contributing

This repository is a read-only mirror, published automatically from Zeish's
internal repository. Pull requests can't be merged here, because the next sync
would not include them. Please open an issue instead.

## License

Each package is licensed under Apache-2.0; see its `LICENSE` file.
