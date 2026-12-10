"""Snapshot a sandbox, then clone it and read the same file from the copy."""

import asyncio
import os

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template=os.environ["ZEISH_TEMPLATE"]) as sandbox:
            await sandbox.files.write("state.txt", b"set up once\n")

            snapshot = await sandbox.snapshot("after-setup")
            print("snapshot", snapshot.status)

            async with await sandbox.clone() as twin:
                print((await twin.files.read("state.txt")).decode(), end="")

            await sandbox.delete_snapshot(snapshot.id)


if __name__ == "__main__":
    asyncio.run(main())
