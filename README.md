# Zeish SDKs

SDKs for [Zeish](https://zei.sh) microVM sandboxes.

| Package           | What it is                                                                | Path                                         |
| ----------------- | ------------------------------------------------------------------------- | -------------------------------------------- |
| `zeish`           | Python SDK, async and sync                                                | [`python/zeish`](python/zeish)               |
| `harbor-zeish`    | [Harbor](https://github.com/harbor-framework/harbor) environment provider | [`python/harbor-zeish`](python/harbor-zeish) |
| Conformance suite | Behaviour every Zeish SDK must share                                      | [`conformance`](conformance)                 |

## Install

The packages are not on PyPI yet. Install from this repository (Python 3.10 or later):

```bash
pip install "zeish @ git+https://github.com/zeishdev/sdk#subdirectory=python/zeish"
```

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

## Guides

1. [Getting started](docs/guides/getting-started.md)
2. [Running commands](docs/guides/running-commands.md)
3. [Files](docs/guides/files.md)
4. [Sandbox lifecycle](docs/guides/lifecycle.md)
5. [Configuration and errors](docs/guides/configuration.md)

Runnable programs are in [`python/examples`](python/examples).

## Contributing

This repository is a read-only mirror, published automatically from Zeish's
internal repository. Pull requests can't be merged here, because the next sync
would not include them. Please open an issue instead.

## License

Each Python package is licensed under Apache-2.0; see its `LICENSE` file.
