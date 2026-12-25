# Running commands

The snippets use the async client; `sandbox` is a running sandbox.

## Run and collect

```python
result = await sandbox.exec.run("make test", cwd="/workspace", env={"CI": "1"}, timeout=600)
print(result.state, result.exit_code)
print(result.stdout, result.stderr)
```

A non-zero exit does not raise. Check `result.ok`, or call `result.check()` to
raise `ExecError`. `state` is one of `exited`, `signaled`, `timed_out` or
`failed_to_start`.

A string runs through `/bin/sh -c`. A list runs the program directly:

```python
await sandbox.exec.run(["python3", "-c", "print('hi')"])
```

Commands run as root unless you pass `user=`. Pass `stdin=` (bytes) to feed standard
input. A command may end without reading all of it, but one that closes its standard
input early and keeps running can raise an error.

## Stream output

```python
async for event in sandbox.exec.stream("make test"):
    if isinstance(event, zeish.Output):
        print(event.stream, event.data.decode(errors="replace"), end="")
    elif isinstance(event, zeish.Exited):
        print("exit", event.exit_code)
```

## Background jobs

`run` and `stream` cannot resume if the connection drops, and `run` keeps at most
8 MiB of output (`result.truncated` is then true). For long or noisy work, start a
detached execution:

```python
job = await sandbox.exec.start("python3 -m http.server 8000", label="web")

status = await job.status()
async for event in job.attach():  # output from the beginning, then the exit
    ...
```

- `await job.wait(timeout=60)` returns when the job exits or the timeout passes.
  Its output is only the retained tail; use `attach()` to read it all.
- `await job.send_input(data)` and `await job.close_stdin()` feed standard input.
- `await job.signal("term")` and `await job.kill()` stop it.

## Windows

A string runs through `cmd.exe`, a list runs the program directly:

```python
await sandbox.exec.run("dir /b & ver")
await sandbox.exec.run(["powershell", "-NoProfile", "-Command", "Get-Process"])
```

Commands start in `C:\workspace` unless you pass `cwd=`, and run as the system account. With
`user=` they raise `NotSupportedError`, since that needs Linux programs.

## Next

[Files](files.md)
