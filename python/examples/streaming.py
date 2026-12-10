"""Print a command's output as it arrives."""

import asyncio
import os

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        async with await z.sandboxes.create(template=os.environ["ZEISH_TEMPLATE"]) as sandbox:
            async for event in sandbox.exec.stream(
                "for i in 1 2 3; do echo step $i; sleep 1; done"
            ):
                if isinstance(event, zeish.Output):
                    print(event.data.decode(errors="replace"), end="", flush=True)
                elif isinstance(event, zeish.Exited):
                    print("exit code", event.exit_code)


if __name__ == "__main__":
    asyncio.run(main())
