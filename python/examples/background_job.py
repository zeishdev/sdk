"""Start a detached command, follow its output, then read its result."""

import asyncio
import os

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template=os.environ["ZEISH_TEMPLATE"]) as sandbox:
            job = await sandbox.exec.start("echo started; sleep 2; echo finished", label="demo")
            async for event in job.attach():
                if isinstance(event, zeish.Output):
                    print(event.data.decode(errors="replace"), end="", flush=True)
            result = await job.wait()
            print(result.state, result.exit_code)


if __name__ == "__main__":
    asyncio.run(main())
