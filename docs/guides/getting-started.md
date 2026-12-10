# Getting started

## Requirements

- Python 3.10 or later (`harbor-zeish` needs 3.12).
- A Zeish API key.
- The ID of a template. A template is the image and size a sandbox starts from.

## Install

```bash
pip install "zeish @ git+https://github.com/zeishdev/sdk#subdirectory=python/zeish"
```

## Create a sandbox

```bash
export ZEISH_API_KEY=...
```

The SDK is async first:

```python
import asyncio

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template="<template id>") as sandbox:
            result = await sandbox.exec.run("python3 -V")
            print(result.stdout)


asyncio.run(main())
```

`zeish.Zeish` has the same API without `await`:

```python
import zeish

with zeish.Zeish() as z:
    with z.sandboxes.create(template="<template id>") as sandbox:
        print(sandbox.exec.run("python3 -V").stdout)
```

`create()` returns once the sandbox is running and can execute a command. If that
takes longer than `ready_timeout` (300 seconds by default), the SDK deletes the
sandbox and raises `ReadyTimeoutError`.

## Templates

```python
for template in z.templates.list():
    print(template.id, template.name, template.cpu, template.memory_mb)
```

Creating a template from a container image is not available through the SDK yet.

## Next

[Running commands](running-commands.md)
