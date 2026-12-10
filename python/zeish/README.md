# zeish

Python SDK for [Zeish](https://zei.sh) microVM sandboxes. Async and sync clients,
Python 3.10 or later.

```bash
pip install "zeish @ git+https://github.com/zeishdev/sdk#subdirectory=python/zeish"
```

```python
import zeish

with zeish.Zeish() as z:  # reads ZEISH_API_KEY
    with z.sandboxes.create(template="<template id>") as sandbox:
        print(sandbox.exec.run("uname -a").stdout)
```

Read the [guides](https://github.com/zeishdev/sdk/tree/main/docs/guides) and
[examples](https://github.com/zeishdev/sdk/tree/main/python/examples).
