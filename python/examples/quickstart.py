"""Create a sandbox, run a command, delete the sandbox."""

import asyncio
import os

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template=os.environ["ZEISH_TEMPLATE"]) as sandbox:
            result = await sandbox.exec.run("uname -a")
            print(result.check().stdout, end="")


if __name__ == "__main__":
    asyncio.run(main())
