# Running commands (TypeScript)

The snippets assume `sandbox` is a running sandbox.

## Run and collect

```ts
const result = await sandbox.exec.run("make test", {
  cwd: "/workspace",
  env: { CI: "1" },
  timeoutMs: 600_000,
});
console.log(result.state, result.exitCode);
console.log(result.stdout, result.stderr);
```

A non-zero exit does not throw. Check `result.ok`, or call `result.check()` to throw
`ExecError`. `state` is one of `exited`, `signaled`, `timed_out` or `failed_to_start`.
`stdoutBytes` and `stderrBytes` hold the raw bytes.

A string runs through `/bin/sh -c`. An array runs the program directly:

```ts
await sandbox.exec.run(["python3", "-c", "print('hi')"]);
```

Commands run as root unless you pass `user`. Pass `stdin` (a string or bytes) to feed
standard input. A command may end without reading all of it, but one that closes its
standard input early and keeps running can throw an error.

## Stream output

```ts
for await (const event of sandbox.exec.stream("make test")) {
  if (event.kind === "output") process.stdout.write(event.data);
  else if (event.kind === "exited") console.log("exit", event.exitCode);
}
```

Events have a `kind` of `started`, `output` or `exited`. To watch output while still
getting a result, pass `onOutput` to `run`.

## Background jobs

`run` and `stream` cannot resume if the connection drops, and `run` keeps at most 8 MiB
of output (`result.truncated` is then true). For long or noisy work, start a detached
execution:

```ts
const job = await sandbox.exec.start("python3 -m http.server 8000", { label: "web" });

const status = await job.status();
for await (const event of job.attach()) {
  // output from the beginning, then the exit
}
```

- `await job.wait({ timeoutMs: 60_000 })` returns when the job exits or the timeout
  passes. Its output is only the retained tail; use `attach()` to read it all.
- `await job.sendInput(data)` and `await job.closeStdin()` feed standard input.
- `await job.signal("term")` and `await job.kill()` stop it.

## Windows

A string runs through `cmd.exe`, an array runs the program directly:

```ts
await sandbox.exec.run("dir /b & ver");
await sandbox.exec.run(["powershell", "-NoProfile", "-Command", "Get-Process"]);
```

Commands start in `C:\workspace` unless you pass `cwd`, and run as the system account. With
`user` they raise `NotSupportedError`, since that needs Linux programs.

## Next

[Files](files.md)
