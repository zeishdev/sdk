"""Write a workspace file, then upload and download a directory."""

import asyncio
import os
import tempfile
from pathlib import Path

import zeish

REMOTE_DIR = os.environ.get("REMOTE_DIR", "/opt/example")


def make_source(tmp: str) -> Path:
    source = Path(tmp, "source")
    source.mkdir()
    (source / "data.txt").write_text("hello from upload\n")
    return source


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template=os.environ["ZEISH_TEMPLATE"]) as sandbox:
            await sandbox.files.write("hello.txt", b"hello from the workspace\n")
            print((await sandbox.files.read("hello.txt")).decode(), end="")

            with tempfile.TemporaryDirectory() as tmp:
                source = make_source(tmp)

                await sandbox.files.upload(source, REMOTE_DIR)
                copy = Path(tmp, "copy")
                await sandbox.files.download(REMOTE_DIR, copy)
                print(await asyncio.to_thread((copy / "data.txt").read_text), end="")


if __name__ == "__main__":
    asyncio.run(main())
