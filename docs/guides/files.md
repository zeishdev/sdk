# Files

There are two ways to move data, with different path rules.

## Workspace files

`read`, `write`, `list`, `stat`, `exists`, `mkdir` and `remove` work inside
`/workspace`. Paths are relative to it.

```python
await sandbox.files.write("src/main.py", b"print('hi')\n")
data = await sandbox.files.read("src/main.py")

for entry in await sandbox.files.list("src"):
    print(entry.type, entry.path, entry.size)

await sandbox.files.remove("src", recursive=True)
```

For large files, `read_stream` yields chunks instead of returning all the bytes.

## Upload and download

`upload` and `download` copy a file or a directory to or from any absolute path,
as root, keeping file modes.

```python
await sandbox.files.upload("./project", "/opt/project")
await sandbox.files.download("/var/log/app", "./logs")
```

Uploading a directory copies its contents into the target. The sandbox image
needs a shell and `tar`; downloads also need `mktemp`, `dd` and `base64`. An upload
keeps an archive in `/workspace` until it is unpacked, so it needs twice the space for a
short time. Where that is not possible, it sends the archive through `stdin`, which is
slower.

## Windows

Workspace files are in `C:\workspace`, and paths relative to it work as on Linux. Transfers
take any path, such as `C:/tests` or `C:\Users\Public\app.log`, and create missing folders.
Both directions keep a copy in the workspace for a short time.

## Next

[Sandbox lifecycle](lifecycle.md)
