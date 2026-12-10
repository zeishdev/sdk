# Examples

```bash
export ZEISH_API_KEY=...
export ZEISH_TEMPLATE=<template id>
python quickstart.py
```

Each example creates its own sandboxes and deletes them before it exits.

| Example                                          | Shows                                   |
| ------------------------------------------------ | --------------------------------------- |
| [`quickstart.py`](quickstart.py)                 | Create a sandbox and run a command      |
| [`streaming.py`](streaming.py)                   | Print output as it arrives              |
| [`background_job.py`](background_job.py)         | Detached execution, `attach` and `wait` |
| [`files.py`](files.py)                           | Workspace files, upload and download    |
| [`snapshot_and_clone.py`](snapshot_and_clone.py) | Snapshot a sandbox and copy it          |
| [`parallel_sandboxes.py`](parallel_sandboxes.py) | Several sandboxes at once               |
